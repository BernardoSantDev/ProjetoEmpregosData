# Arquitetura e fluxo de dados

## Visão geral

O Observatório de Estágios utiliza Python para coleta e transformação dos anúncios, pandas para manipulação dos dados, Flask para servir a interface/API e JavaScript com Chart.js para a visualização.

A aplicação não exige banco de dados: os resultados da última pesquisa bem-sucedida ficam em arquivos CSV e JSON na pasta local `dados/`.

## Componentes

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | Escolha da área e das fontes, orquestração da coleta pelo terminal |
| `coletor.py` | Pesquisa de vagas na Gupy |
| `coletor_infojobs.py` | Pesquisa de vagas no InfoJobs |
| `coletor_superestagios.py` | Busca de anúncios e detalhes no Super Estágios |
| `padronizar.py` | Consolidação, normalização de campos e classificação |
| `deduplicar.py` | Identificação e consolidação de oportunidades repetidas |
| `analise.py` | Indicadores, distribuições e JSON do dashboard |
| `pesquisa_web.py` | Execução isolada da pesquisa web e publicação dos resultados |
| `app.py` | Rotas Flask, filtros, ordenação, paginação e estado da pesquisa |
| `templates/index.html` | Estrutura da interface |
| `static/js/search.js` | Início da pesquisa e consulta periódica de progresso |
| `static/js/table.js` | Filtros, links, ordenação e paginação |
| `static/js/charts.js` | Gráficos do dashboard |
| `static/css/style.css` | Estilização responsiva |

## Fluxo de uma pesquisa iniciada pelo dashboard

1. O navegador envia a área e a opção de fontes para `POST /api/pesquisa`.
2. `app.py` valida a solicitação, impede o início de outra pesquisa simultânea e cria uma thread para acompanhar a execução.
3. `pesquisa_web.py` copia os módulos necessários para uma pasta temporária e inicia outro processo Python.
4. O processo executa a coleta, a padronização, a deduplicação e a análise, gerando CSV e JSON temporários.
5. Mensagens de progresso são encaminhadas ao estado da pesquisa; o navegador consulta `GET /api/pesquisa/status`.
6. Havendo sucesso e os arquivos essenciais, a aplicação publica os resultados em `dados/` e atualiza a página.
7. Se a coleta falhar ou não produzir resultados válidos, a publicação é interrompida e a base anterior permanece disponível nos casos de falha previstos.

Os arquivos de dados são substituídos individualmente sob trava de leitura/escrita; essa proteção não equivale a uma transação única entre todos os arquivos do sistema de arquivos. A aplicação é voltada a execução local.

## Arquivos gerados

A lista exata varia de acordo com as fontes consultadas, mas os principais resultados são:

| Arquivo | Conteúdo |
|---|---|
| `dados/vagas_gupy.csv` | Anúncios encontrados na Gupy |
| `dados/vagas_infojobs_atual.csv` | Anúncios obtidos no InfoJobs |
| `dados/links_superestagios.csv` | Links identificados no Super Estágios |
| `dados/vagas_superestagios.csv` | Detalhes de anúncios coletados |
| `dados/vagas_padronizadas.csv` | Base consolidada com campos normalizados |
| `dados/vagas_unicas.csv` | Base de oportunidades após deduplicação |
| `dados/dashboard_dados.json` | Indicadores e lista de vagas para a interface |

Os arquivos são **resultados locais**, não dados de exemplo versionados no repositório.

## Campos principais da base padronizada

- **Identificação:** `fonte`, `id_fonte`, `id_unico`, `url`.
- **Oportunidade:** `titulo`, `empresa`, `descricao`, `tipo_vaga`, `classificacao_estagio`.
- **Localização:** `cidade`, `estado`, `localizacao`, `modalidade`.
- **Remuneração:** `salario_texto`, `bolsa_valor`, `bolsa_min`, `bolsa_max`.
- **Datas e requisitos:** `data_publicacao`, `prazo_inscricao`, `cursos`, `escolaridade`, `experiencia`.
- **Pesquisa:** `termo_busca`, `area_pesquisada`, `compatibilidade_area`, `revisao_necessaria`.

Em `vagas_unicas.csv`, campos adicionais podem registrar os anúncios e links associados à mesma oportunidade, como `qtd_anuncios`, `fontes_origem` e `urls_origem`.

## Interpretação dos indicadores

- **Anúncios:** quantidade de registros coletados, antes de consolidar repetições.
- **Oportunidades únicas:** quantidade após deduplicação automática.
- **Bolsa média/mediana:** calculada somente a partir de valores numéricos disponíveis; faixas podem ser representadas pelo ponto médio para fins de referência.
- **Competências:** menções extraídas automaticamente de descrições; não representam necessariamente exigências obrigatórias.
- **Ranking de empresas:** utiliza empresas identificadas, excluindo designações genéricas ou confidenciais, conforme as regras da análise.

Uma mesma oportunidade pode ter mais de um anúncio e mais de um link. Por isso, os totais por fonte não devem ser confundidos automaticamente com o número de oportunidades únicas.

## Pontos de atenção

- O fluxo iniciado por `main.py` pelo terminal remove resultados anteriores antes de uma nova coleta. Já a pesquisa pelo dashboard usa processamento isolado e publica após êxito.
- A identificação de duplicatas é deliberadamente conservadora para evitar agrupar vagas distintas apenas por semelhança de texto.
- A aplicação não possui autenticação, controle de acesso multiusuário nem armazenamento histórico de várias pesquisas.
- O dashboard faz uso de uma biblioteca de gráficos carregada de uma CDN, o que requer conexão à internet para essa parte da interface.
