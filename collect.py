"""Radar Concursos: coleta de notícias RSS e dados abertos Vagalix.

Somente títulos, links, datas e metadados; não copia matérias nem usa a base PCI.
Python 3.11+, sem dependências e sem chaves de API.
"""
import concurrent.futures
import csv
import datetime as dt
import email.utils
import hashlib
import html
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
NOW = dt.datetime.now(dt.timezone.utc)
STAMP = NOW.isoformat()
STATES = dict(zip(
    'AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO'.split(),
    ['Acre','Alagoas','Amapá','Amazonas','Bahia','Ceará','Distrito Federal','Espírito Santo','Goiás','Maranhão','Mato Grosso','Mato Grosso do Sul','Minas Gerais','Pará','Paraíba','Paraná','Pernambuco','Piauí','Rio de Janeiro','Rio Grande do Norte','Rio Grande do Sul','Rondônia','Roraima','Santa Catarina','São Paulo','Sergipe','Tocantins']))
AREAS = {
    'Policial e militar': r'\b(policia|policial|policiais|militar|militares|bombeiro|bombeiros|guarda|marinha|exercito|aeronautica|prf|pmmg|pmgo|pmsp|pm|pf|pc)\b',
    'Tribunais e jurídica': r'\b(tribunal|tribunais|judiciario|judicial|justica|defensoria|defensor|procurador|procuradoria|ministerio publico|tj|trt|tre|trf|mp|dpe|dpu|advogado)\b',
    'Fiscal e controle': r'\b(auditor|auditoria|fiscal|fisco|receita|sefaz|sefin|controladoria|contas|tce|tcu|cgu|tributario|tributaria)\b',
    'Administrativa': r'\b(administrativo|administrativa|administracao|assistente|tecnico|analista|camara|prefeitura|assembleia)\b',
    'Educação': r'\b(professor|professores|docente|docentes|educacao|pedagogo|pedagogia|universidade|instituto federal|ufmg|ufg|ifgoiano|ufscar|ufrj|ufsp)\b',
    'Saúde': r'\b(saude|medico|medicos|enfermeiro|enfermagem|hospital|dentista|farmaceutico|psicologo|ebserh|nutricionista|cofen|coren)\b',
    'Bancária': r'\b(banco|bancario|bancaria|caixa economica|banrisul|bnb|basa|bacen)\b',
    'Tecnologia': r'\b(tecnologia|informatica|programador|desenvolvedor|dataprev|serpro|ti)\b',
}
QUERIES = [
    ('panorama', '"concurso público" (edital OR inscrições OR retificação) when:21d'),
    ('policial', '(concurso OR edital) (polícia OR policial OR militar OR bombeiros OR guarda) when:21d'),
    ('oficiais', '("concurso público" OR "processo seletivo") (site:gov.br OR site:jus.br OR site:mp.br OR site:leg.br) when:21d'),
]

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')

def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]*>', ' ', s or ''))).strip()

def safe_url(s):
    try:
        p = urllib.parse.urlparse(s or '')
        return s if p.scheme in ('https','http') and p.netloc and not p.username else ''
    except ValueError:
        return ''

def classify(title):
    n = norm(title)
    ufs = []
    for uf, name in STATES.items():
        # Siglas exigem maiúsculas para não confundir "se", "no Pará" etc.
        name_match = re.search(r'\bPará\b', title, re.I) if uf == 'PA' else re.search(r'\b'+re.escape(norm(name))+r'\b', n)
        if re.search(r'(?<![A-Za-zÀ-ÿ])'+uf+r'(?![A-Za-zÀ-ÿ])', title) or name_match:
            ufs.append(uf)
    if 'MS' in ufs and 'mato grosso do sul' in n and 'mato grosso' in n:
        ufs = [x for x in ufs if x != 'MT']
    for match in re.finditer(r'\b(?:PM|PC|TJ|MP|TCE|DPE)[- ]?([A-Z]{2})\b',title):
        if match.group(1) in STATES and match.group(1) not in ufs: ufs.append(match.group(1))
    areas = [a for a, pattern in AREAS.items() if re.search(pattern,n)] or ['Não identificada']
    if re.search(r'\b(?:TJ|MP|DPE|TRT|TRE|TRF)[- ]?[A-Z0-9]{1,3}\b',title) and 'Tribunais e jurídica' not in areas:
        areas = [x for x in areas if x != 'Não identificada']+['Tribunais e jurídica']
    if re.search(r'suspens|suspende|cancelad|anulad', n): stage = 'Suspensão ou cancelamento'
    elif re.search(r'retifica|corrige edital', n): stage = 'Retificação'
    elif re.search(r'prorroga|reabr|reabert', n): stage = 'Prazo alterado'
    elif re.search(r'gabarito|resultado|homologad|homologacao|nomea|convoca', n): stage = 'Provas e resultados'
    elif re.search(r'inscri', n): stage = 'Inscrições na notícia'
    elif re.search(r'proximos dias|edital.{0,20}(previst|pode|sera)|pode sair|previsao de edital',n): stage = 'Previsão ou preparação'
    elif re.search(r'\bedital\b.{0,25}(publicad|divulgad|aberto)|\b(?:publica|divulga|lanca|sai|saiu)\b.{0,20}\bedital\b', n): stage = 'Edital publicado'
    elif re.search(r'banca.{0,20}(definid|contratad|escolhid)', n): stage = 'Banca definida'
    elif re.search(r'autorizad|autoriza concurso', n): stage = 'Autorização'
    elif re.search(r'previst|previsao|pode sair|expectativa|comissao', n): stage = 'Previsão ou preparação'
    else: stage = 'Atualização'
    levels = [label for term,label in [('fundamental','Fundamental'),('medio','Médio'),('tecnico','Técnico'),('superior','Superior')] if re.search(r'\b(?:nivel|ensino)\s+'+term+r'\b',n)]
    v = re.search(r'\b(\d[\d.]*\s*(?:mil)?)\s+vagas\b',n)
    salary = re.search(r'R\$\s*\d[\d.,]*(?:\s*mil)?\b',title,re.I)
    # Manchetes truncadas (ex.: "R$ 37 mi") não são valores confiáveis.
    if salary and re.match(r'\s*mi\b', title[salary.end():], re.I):
        salary = None
    return dict(ufs=ufs,areas=areas,stage=stage,levels=levels,vacancies=v.group(1) if v else None,salary=salary.group(0) if salary else None)

def relevant(title, publisher):
    if norm(publisher) in ['instagram','facebook','youtube','tiktok']: return False
    return bool(re.search(r'\bconcursos?\b|\bcpnu\b|\bcnu\b|processo seletivo|selecao publica',norm(title)))

def download(url, user_agent=None):
    req = urllib.request.Request(url, headers={'User-Agent':user_agent or 'RadarConcursos/1.0 (RSS reader; hourly)','Accept':'*/*'})
    with urllib.request.urlopen(req,timeout=25) as response:
        if int(response.headers.get('Content-Length','0')) > 8_000_000: raise ValueError('Fonte muito grande')
        data = response.read(8_000_001)
        if len(data)>8_000_000: raise ValueError('Fonte muito grande')
        return data

def parse_rss(data, source_id):
    root = ET.fromstring(data)
    if not root.tag.endswith('rss') and 'RDF' not in root.tag: raise ValueError('Resposta não é RSS')
    result = []
    for item in root.findall('.//item'):
        source = item.find('source')
        publisher = clean(source.text if source is not None else 'Agência Brasil')
        source_url = safe_url(source.attrib.get('url','')) if source is not None else 'https://agenciabrasil.ebc.com.br'
        title = clean(item.findtext('title'))
        if title.endswith(' - '+publisher): title=title[:-len(' - '+publisher)]
        url = safe_url(item.findtext('link'))
        if not url or not title: continue
        if not relevant(title,publisher): continue
        # RSS nacionais generalistas: só concursos ou seleções de pessoal.
        if source_id=='agencia-brasil' and not re.search(r'concurso|cpnu|\bcnu\b|processo seletivo',norm(title)): continue
        # Exclui anúncios de aulas e questões sem notícia de edital/andamento.
        if re.search(r'gabarito extraoficial|resumo para concursos|aula gratuita|cupom|curso gratuito|questoes comentadas|simulado gratuito',norm(title)): continue
        try: published=email.utils.parsedate_to_datetime(item.findtext('pubDate')).astimezone(dt.timezone.utc)
        except (TypeError,ValueError): continue
        if published > NOW+dt.timedelta(days=1) or published < NOW-dt.timedelta(days=120): continue
        fields=classify(title)
        host=urllib.parse.urlparse(source_url).hostname or ''
        official = any(host.endswith(x) for x in ('.gov.br','.jus.br','.mp.br','.leg.br','.edu.br'))
        ident=hashlib.sha256((norm(title)+'|'+publisher).encode()).hexdigest()[:20]
        summary=[]
        if fields['vacancies']: summary.append('Vagas citadas: '+fields['vacancies']+'.')
        if fields['salary']: summary.append('Valor citado: '+fields['salary']+'.')
        if fields['levels']: summary.append('Escolaridade citada: '+', '.join(fields['levels'])+'.')
        if not summary: summary.append('Publicação sobre '+fields['stage'].lower()+'. Consulte a fonte para cargos, requisitos e cronograma.')
        result.append(dict(id=ident,title=title,url=url,source=publisher,source_url=source_url,official=official,published_at=published.isoformat(),observed_at=STAMP,first_seen_at=STAMP,summary=' '.join(summary),kind='noticia',status='Não verificada no edital',**fields))
    return result

def feed_job(key,q):
    url='https://news.google.com/rss/search?'+urllib.parse.urlencode(dict(q=q,hl='pt-BR',gl='BR',ceid='BR:pt-419'))
    for attempt in range(2):
        try:
            rows=parse_rss(download(url),key)
            return rows,dict(id=key,name='Índice de notícias · '+key,url=url,ok=True,count=len(rows),checked_at=STAMP)
        except Exception as e:
            if attempt==0: time.sleep(2)
    return [],dict(id=key,name='Índice de notícias · '+key,url=url,ok=False,count=0,error=type(e).__name__,checked_at=STAMP)

def catalog_job():
    url='https://www.vagalix.com.br/dados/concursos-abertos.json'
    try:
        raw=json.loads(download(url)); rows=[]
        if raw.get('licenca')!='CC BY 4.0' or not isinstance(raw.get('concursos'),list):
            raise ValueError('Formato ou licença inesperados')
        ref=dt.date.fromisoformat(raw['data_referencia'])
        if ref > NOW.date()+dt.timedelta(days=1) or ref < NOW.date()-dt.timedelta(days=10):
            raise ValueError('Catálogo sem atualização recente')
        for c in raw['concursos']:
            slug=str(c.get('slug') or '')
            page=safe_url(c.get('url'))
            if not slug or not page or not clean(c.get('orgao')): continue
            end=str(c.get('inscricao_fim') or '')
            try:
                if dt.date.fromisoformat(end)<NOW.date(): continue
            except ValueError: continue
            uf=str(c.get('uf') or '').upper()
            def amount(key):
                try:
                    n=float(c[key])
                    return n if 0<n<1_000_000 else None
                except (ValueError,TypeError,KeyError): return None
            def datefield(key):
                try: return dt.date.fromisoformat(str(c.get(key))).isoformat()
                except ValueError: return None
            levels=c.get('niveis') or []
            if isinstance(levels,str): levels=levels.split(',')
            levels=[{'medio':'Médio','tecnico':'Técnico','superior':'Superior','fundamental':'Fundamental'}.get(norm(str(v).strip())) for v in levels]
            levels=[v for v in levels if v]
            title=clean(c['orgao'])
            areas=classify(title)['areas']
            rows.append(dict(id='vagalix:'+slug,title=title,url=page,edital_url=safe_url(c.get('edital_url')),
                source='Vagalix',source_url='https://www.vagalix.com.br/dados/',license='CC BY 4.0',
                ufs=[uf] if uf in STATES else [],areas=areas,levels=levels,
                vacancies=c.get('vagas') if isinstance(c.get('vagas'),int) and c['vagas']>=0 else None,
                reserve=bool(c.get('cadastro_reserva')),salary_min=amount('salario_min'),salary_max=amount('salario_max'),
                banca=clean(c.get('banca')),city=clean(c.get('cidade')),inscricao_inicio=datefield('inscricao_inicio'),
                inscricao_fim=end,prova=datefield('prova'),conferido_em=datefield('conferido_em'),
                reference_date=ref.isoformat(),kind='concurso'))
        if not rows: raise ValueError('Catálogo vazio')
        return rows,dict(id='vagalix',name='Vagalix · dados abertos CC BY 4.0',url='https://www.vagalix.com.br/dados/',ok=True,count=len(rows),checked_at=STAMP)
    except Exception as e:
        return [],dict(id='vagalix',name='Vagalix · dados abertos CC BY 4.0',url='https://www.vagalix.com.br/dados/',ok=False,count=0,error=type(e).__name__,checked_at=STAMP)

def brasil_job():
    url='https://brasilemregra.com.br/dados/concursos.csv'
    source_url='https://brasilemregra.com.br/dados/concursos/'
    try:
        raw=download(url,'Mozilla/5.0 (compatible; RadarConcursos/1.0; dados abertos)')
        reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter=';')
        expected={'orgao','uf','cargo','vagas','salario_maximo','escolaridade','inscricoes_ate','pagina'}
        if not reader.fieldnames or not expected.issubset(reader.fieldnames):
            raise ValueError('Cabeçalho CSV inesperado')
        rows=[]
        for c in reader:
            title=clean(c.get('orgao')); page=safe_url(c.get('pagina'))
            if not title or not page: continue
            end=str(c.get('inscricoes_ate') or '').strip()
            try:
                if dt.date.fromisoformat(end)<NOW.date(): continue
            except ValueError: continue
            try:
                salary=float(str(c.get('salario_maximo') or '').replace('.','').replace(',','.'))
                if not 0<salary<1_000_000: salary=None
            except ValueError: salary=None
            vacancies_raw=str(c.get('vagas') or '').strip()
            vacancies=int(vacancies_raw) if vacancies_raw.isdigit() else None
            level={'medio':'Médio','tecnico':'Técnico','superior':'Superior','fundamental':'Fundamental'}.get(norm(str(c.get('escolaridade') or '').strip()))
            uf=str(c.get('uf') or '').strip().upper()
            if uf not in STATES: uf=''
            start=str(c.get('inscricoes_de') or '').strip()
            try: dt.date.fromisoformat(start)
            except ValueError: start=None
            cargo=clean(c.get('cargo'))
            rows.append(dict(id='brasil-em-regra:'+hashlib.sha256(page.encode()).hexdigest()[:20],
                title=title,cargo=cargo,url=page,edital_url='',source='Brasil em Regra',source_url=source_url,
                license='CC BY 4.0',ufs=[uf] if uf else [],areas=classify(title+' '+cargo)['areas'],
                levels=[level] if level else [],vacancies=vacancies,reserve='reserva' in norm(vacancies_raw),
                salary_min=None,salary_max=salary,banca='',city='',inscricao_inicio=start,
                inscricao_fim=end,prova=None,conferido_em=None,reference_date=NOW.date().isoformat(),kind='concurso'))
        if len(rows)<100: raise ValueError('CSV incompleto')
        return rows,dict(id='brasil-em-regra',name='Brasil em Regra · dados abertos CC BY 4.0',
            url=source_url,ok=True,count=len(rows),checked_at=STAMP)
    except Exception as e:
        return [],dict(id='brasil-em-regra',name='Brasil em Regra · dados abertos CC BY 4.0',
            url=source_url,ok=False,count=0,error=type(e).__name__,checked_at=STAMP)

def collect():
    target=ROOT/'data'/'news.json'
    previous=json.loads(target.read_text()) if target.exists() else {'items':[]}
    found=[]; health=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs=[pool.submit(feed_job,k,q) for k,q in QUERIES]
        catalog_future=pool.submit(catalog_job)
        brasil_future=pool.submit(brasil_job)
        for future in concurrent.futures.as_completed(jobs):
            rows, status=future.result(); found.extend(rows);health.append(status)
        vagalix,catalog_status=catalog_future.result()
        brasil,brasil_status=brasil_future.result()
        health.extend([catalog_status,brasil_status])
    healthy=[s for s in health if s['ok']]
    if not healthy:
        print('Todas as fontes falharam; arquivo anterior preservado.',file=sys.stderr)
        raise SystemExit(1)
    merged={x['id']:x for x in previous.get('items',[]) if x.get('kind')=='noticia' and x.get('published_at','') >= (NOW-dt.timedelta(days=120)).isoformat() and relevant(x['title'],x['source'])}
    for row in found:
        if row['id'] in merged: row['first_seen_at']=merged[row['id']].get('first_seen_at',STAMP)
        merged[row['id']]=row
    items=sorted(merged.values(),key=lambda x:x['published_at'],reverse=True)[:2000]
    if not vagalix:
        vagalix=[x for x in previous.get('contests',[]) if x.get('source')=='Vagalix' and x.get('inscricao_fim','') >= NOW.date().isoformat()]
    if not brasil:
        brasil=[x for x in previous.get('contests',[]) if x.get('source')=='Brasil em Regra' and x.get('inscricao_fim','') >= NOW.date().isoformat()]
    contests=brasil+vagalix
    if not items and not contests: raise SystemExit('Coleta sem registros. Não publica base vazia.')
    output=dict(schema_version=3,updated_at=STAMP,refresh_minutes=30,coverage='Registros de inscrições abertas das bases Brasil em Regra e Vagalix (CC BY 4.0), com possível sobreposição; cobertura parcial. Notícias RSS complementares.',items=items,contests=contests,sources=sorted(health,key=lambda x:x['id']))
    target.parent.mkdir(exist_ok=True)
    temp=target.with_suffix('.tmp');temp.write_text(json.dumps(output,ensure_ascii=False,separators=(',',':')));temp.replace(target)
    print(json.dumps({'items':len(items),'sources_ok':len(healthy),'sources_total':len(health),'updated_at':STAMP},ensure_ascii=False))

if __name__=='__main__': collect()
