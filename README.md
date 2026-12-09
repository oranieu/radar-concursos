# Radar Concursos

Site: https://oranieu.github.io/radar-concursos/

## Fontes

O catálogo de inscrições abertas vem do [Vagalix Dados Abertos](https://www.vagalix.com.br/dados/), sob licença CC BY 4.0, com atribuição e link em cada ficha. O arquivo JSON fornece órgão, UF, cidade, banca, vagas, salário mínimo e máximo, prazo, prova e URL do edital quando disponíveis. A fonte atualiza sua própria base diariamente; o site coleta esse arquivo duas vezes por hora.

Os índices RSS de notícias complementam o catálogo na aba Notícias. Etapa, estado e área inferidos de manchetes podem falhar. A fonte Querido Diário foi retirada após erros recorrentes de conexão. O PCI Concursos não é integrado sem autorização de uso em terceiros.

A cobertura é parcial e não equivale a um cadastro oficial de todos os concursos. Confira retificações, cargos e requisitos no edital ou na banca. Matérias em comum exigem o conteúdo programático dos editais e ainda não são fornecidas nesta base.

## Operação

O fluxo `.github/workflows/update.yml` agenda coletas aos minutos 17 e 47 de cada hora UTC. O GitHub pode atrasar a execução. A página verifica novas publicações a cada cinco minutos enquanto aberta. Se uma fonte falhar, a última base disponível é preservada e a saúde da fonte aparece no site. Favoritos e alertas ficam apenas no navegador.

Para executar manualmente, use Actions > Atualizar e publicar Radar Concursos > Run workflow. Python 3.12 sem dependências externas: `python collect.py`.
