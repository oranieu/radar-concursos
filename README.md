# Radar Concursos

Site: https://oranieu.github.io/radar-concursos/

## Fontes

O catálogo combina dois conjuntos de dados CC BY 4.0: [Brasil em Regra](https://brasilemregra.com.br/dados/concursos/) (CSV de inscrições abertas, com cargo, vagas, salário e prazo) e [Vagalix](https://www.vagalix.com.br/dados/) (JSON com banca, prova e link do edital quando disponíveis). A atribuição e o link aparecem em cada ficha. Pode haver sobreposição: o número exibido é de registros das fontes, não um total nacional sem duplicatas. As fontes atualizam suas próprias bases em ritmos diferentes; o site coleta duas vezes por hora.

Os índices RSS de notícias complementam o catálogo na aba Notícias. Etapa, estado e área inferidos de manchetes podem falhar. A fonte Querido Diário foi retirada após erros recorrentes de conexão. O PCI Concursos não é integrado sem autorização de uso em terceiros.

A cobertura é parcial e não equivale a um cadastro oficial de todos os concursos. O [PCI Concursos](https://www.pciconcursos.com.br/mapa) tem cobertura maior, mas seus termos não autorizam a redistribuição ou integração da base sem permissão escrita. Confira retificações, cargos e requisitos no edital ou na banca. Matérias em comum exigem o conteúdo programático dos editais e ainda não são fornecidas nesta base.

## Operação

O fluxo `.github/workflows/update.yml` agenda coletas aos minutos 17 e 47 de cada hora UTC. O GitHub pode atrasar a execução. A página verifica novas publicações a cada cinco minutos enquanto aberta. Se uma fonte falhar, a última base disponível é preservada e a saúde da fonte aparece no site. Favoritos e alertas ficam apenas no navegador.

Para executar manualmente, use Actions > Atualizar e publicar Radar Concursos > Run workflow. Python 3.12 sem dependências externas: `python collect.py`.
