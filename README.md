# Radar Concursos

Painel de publicações sobre concursos públicos com filtros, favoritos e atualização automática.

## Uso
Site público no GitHub Pages. A atualização é agendada a cada hora (17 minutos depois da hora UTC) pelo GitHub Actions. A página verifica novas coletas a cada 5 minutos enquanto aberta. Favoritos são mantidos somente no navegador.

## Fonte e alcance
O índice RSS de notícias fornece títulos, data, veículo e links; o projeto não reproduz o texto integral das matérias. Classificações por estado, área e etapa são inferidas do título. A API pública Querido Diário fornece ocorrências em diários municipais quando responde, com atribuição (CC BY 4.0). Cada registro representa uma publicação, não um concurso consolidado. A situação de inscrições e documentos oficiais precisam ser conferidos no órgão ou banca. A cobertura é parcial e o serviço pode ter atraso.

O PCI Concursos não é integrado, pois seus termos exigem autorização para uso em sites de terceiros.

## Operação
O fluxo `.github/workflows/update.yml` coleta notícias, preserva registros por até 120 dias e publica no GitHub Pages. Falha total mantém a última base e interrompe o fluxo; falhas parciais são indicadas no site. Configurar Settings > Pages > Build and deployment > GitHub Actions. Executar o fluxo manualmente na aba Actions para a primeira publicação.

O GitHub Pages e runners padrão de Actions são gratuitos em repositórios públicos, sujeitos aos limites. Agendamentos podem atrasar ou parar após 60 dias de inatividade no repositório. Acompanhe a aba Actions.

Python 3.11+ sem dependências: `python collect.py`.
