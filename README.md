# Observatório de Estágios

**Plataforma de coleta, padronização, deduplicação e análise exploratória de oportunidades de estágio.**

O Observatório de Estágios é uma aplicação em Python com dashboard web em Flask. O usuário informa uma área ou curso, escolhe uma ou todas as fontes de pesquisa e acompanha a coleta. As oportunidades são consolidadas em uma base padronizada, analisadas e disponibilizadas em indicadores, gráficos e uma tabela interativa.

O projeto foi desenvolvido para trabalhar com **diferentes áreas de formação**, não apenas uma área específica. A disponibilidade e a qualidade das vagas dependem dos anúncios publicados pelas plataformas consultadas.

Ao reunir práticas de **Engenharia de Dados** (extração, transformação e qualidade), **Análise de Dados** (indicadores e análise exploratória) e **Desenvolvimento Web** (Flask e visualizações interativas), o Observatório demonstra um fluxo completo: dos anúncios públicos até informações estruturadas para consulta. O repositório também inclui testes automatizados e integração contínua com GitHub Actions.

## Acessar o projeto online

**[Abrir o Observatório de Estágios — versão pública](https://observatorio-estagios-8qlq.onrender.com)**

A versão pública permite pesquisar oportunidades por área ou curso diretamente no navegador, acompanhar a coleta e explorar os resultados com gráficos, filtros e tabela. **Cada visitante consulta seus próprios resultados**, portanto o painel pode começar vazio em uma nova sessão. As buscas são limitadas para evitar sobrecarga das plataformas consultadas.

Hospedado no **Render (plano gratuito)**: o primeiro acesso pode ser mais lento após um período de inatividade e os resultados são armazenados temporariamente, podendo desaparecer após reinicializações do serviço. A disponibilidade das pesquisas depende das plataformas externas.

## Demonstração do dashboard

As imagens abaixo são capturas reais da interface, obtidas durante pesquisas de oportunidades. Os números apresentados variam conforme a área consultada, o momento da coleta e a disponibilidade de anúncios nas plataformas.

### Visão geral e indicadores

O painel resume oportunidades únicas, anúncios coletados, empresas identificadas, bolsa média de referência e participação das plataformas. Gráficos interativos facilitam a exploração dos resultados.

![Visão geral do Observatório de Estágios, com indicadores e gráfico de participação das plataformas](docs/images/01-visao-geral.webp)

### Pesquisa automatizada com acompanhamento

É possível informar a área ou o curso, selecionar as fontes de dados e iniciar uma coleta pelo próprio navegador. O sistema exibe o andamento e mantém visível a base da última pesquisa bem-sucedida enquanto a nova é processada.

![Pesquisa de estágios em TI com loading e barra de progresso no dashboard](docs/images/02-pesquisa-em-andamento.webp)

### Exploração e filtros de oportunidades

A tabela permite pesquisar vagas, filtrar por estado, cidade, modalidade e plataforma, ordenar por atributos como bolsa e acessar os anúncios originais. Os resultados são apresentados com paginação.

![Tabela de oportunidades com filtros, ordenação por bolsa e links para os anúncios](docs/images/06-tabela-oportunidades.webp)

<details>
<summary><strong>Ver mais análises e gráficos do dashboard</strong></summary>

**Localização e modalidade** — comparação entre estados com mais anúncios e distribuição entre vagas presenciais, híbridas, remotas e sem modalidade informada.

![Distribuição geográfica das vagas e modalidades de trabalho](docs/images/03-distribuicao.webp)

**Empresas e remuneração** — ranking dos anunciantes identificados, faixas de bolsa e cobertura dos valores informados nos anúncios.

![Ranking de empresas e análises das bolsas de estágio](docs/images/04-empresas-e-bolsas.webp)

**Competências e formação** — menções extraídas das descrições das oportunidades e cursos mencionados nos anúncios, junto à interface de filtros.

![Competências, cursos mencionados e filtros das oportunidades](docs/images/05-competencias.webp)

</details>

## Funcionalidades

- Pesquisa por área/curso, com seleção de **Gupy**, **InfoJobs**, **Super Estágios** ou todas as fontes.
- Coleta automatizada de anúncios públicos, com indicação da etapa atual e loading no dashboard.
- Padronização de títulos, empresas, localidades, modalidade, informações de bolsa, datas e demais campos disponíveis.
- Classificação de anúncios e verificação de compatibilidade com a área pesquisada.
- Deduplicação automática e conservadora, preservando a rastreabilidade dos links de origem.
- Análise exploratória com oportunidades únicas, anúncios por plataforma, empresas, localidades, modalidades, bolsas, competências e formação.
- Dashboard responsivo com gráficos interativos (Chart.js).
- Tabela pesquisável com filtros por estado, cidade, modalidade e fonte, além de ordenação e paginação.
- Execução de novas pesquisas diretamente no navegador, sem precisar usar o terminal para cada busca.
- Proteção dos dados anteriores quando uma pesquisa **iniciada pelo dashboard** não produz resultados válidos.
- Suíte com **68 testes automatizados**, aprovados em uma execução local na etapa de validação do projeto.

## Tecnologias

| Camada | Ferramentas |
|---|---|
| Coleta e tratamento | Python, Requests, Beautiful Soup, pandas |
| Deduplicação | Python, normalização de texto e comparação de similaridade |
| Análise | pandas, estatística descritiva |
| Backend web | Flask, API HTTP/JSON |
| Interface | HTML, CSS, JavaScript, Chart.js |
| Qualidade | `unittest`, `unittest.mock` |
| Versionamento | Git e GitHub |

## Como funciona

```mermaid
flowchart TD
    A[Escolha da área e das fontes] --> B[Coleta de anúncios]
    B --> C[Gupy / InfoJobs / Super Estágios]
    C --> D[Padronização e classificação]
    D --> E[Deduplicação e preservação dos links]
    E --> F[Análise exploratória]
    F --> G[CSV de oportunidades e JSON de indicadores]
    G --> H[Dashboard Flask]
    H --> I[Gráficos, filtros e tabela]
```

Cada pesquisa reúne os resultados da área escolhida. O dashboard exibe a **última pesquisa concluída com sucesso**; pesquisas web que falham preservam a base anterior. Os arquivos gerados ficam localmente em `dados/`.

> Atenção: a execução interativa por `python main.py` tem um fluxo diferente: ela remove os arquivos de pesquisas anteriores ao iniciar uma nova busca. Para manter os resultados antigos caso a coleta falhe, utilize o formulário do dashboard.

## Instalação

**Requisitos:** Python 3.10 ou superior, `pip` e acesso à internet para consultar as plataformas. Os gráficos dependem do carregamento do Chart.js por CDN.

1. Clone ou baixe este repositório e abra a pasta `ProjetoEmpregosData` em um terminal.
2. Crie e ative um ambiente virtual.
3. Instale as dependências.
4. Inicie o servidor Flask.

### Windows — PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

Se a política do PowerShell impedir a ativação do ambiente, execute **apenas para a sessão atual**:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

Acesse **http://127.0.0.1:5000** no navegador.

### Linux e macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python app.py
```

### Primeira pesquisa

Ao abrir a aplicação pela primeira vez, a página pode apresentar zero oportunidades. Isso é esperado. Preencha **Área ou curso**, escolha as plataformas e clique em **Pesquisar vagas**. Aguarde a conclusão da coleta, padronização e análise; os indicadores serão atualizados ao final.

No painel, as buscas são executadas em um processo separado e o status é consultado periodicamente pelo navegador. É possível acompanhar a plataforma atual e, quando disponível, a quantidade de anúncios verificados. Uma consulta pode levar vários minutos e pode ser limitada pelas plataformas externas.

## Execução alternativa pelo terminal

```powershell
python main.py
```

O programa solicita a área e a fonte de pesquisa (1: Gupy; 2: InfoJobs; 3: Super Estágios; 4: todas) e executa o processamento. Para visualizar os resultados no dashboard, execute depois `python app.py`.

## Estrutura principal

```text
ProjetoEmpregosData/
├── app.py
├── main.py
├── pesquisa_web.py
├── coletor.py
├── coletor_infojobs.py
├── coletor_superestagios.py
├── padronizar.py
├── deduplicar.py
├── analise.py
├── templates/
│   └── index.html
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       ├── charts.js
│       ├── search.js
│       └── table.js
├── dados/                    # Gerado localmente; não versionado
├── tests/
│   ├── test_integracao.py
│   ├── test_robustez.py
│   ├── test_areas.py
│   └── test_seguranca.py
├── scripts/
│   └── benchmark_desempenho.py
├── docs/
│   ├── ARQUITETURA.md
│   ├── API.md
│   ├── TESTES.md
│   └── PUBLICACAO_GITHUB.md
├── requirements.txt
└── .gitignore
```

A pasta `dados/` contém arquivos derivados da coleta, como `vagas_padronizadas.csv`, `vagas_unicas.csv` e `dashboard_dados.json`. Ela é criada durante o uso da aplicação e está excluída do Git pelo `.gitignore`.

## API local

O dashboard utiliza endpoints JSON para consultar indicadores, filtros, vagas e andamento das pesquisas.

| Método | Rota | Finalidade |
|---|---|---|
| `GET` | `/` | Página principal |
| `GET` | `/api/status` | Resumo da base exibida |
| `GET` | `/api/indicadores` | Indicadores e agregações |
| `GET` | `/api/filtros` | Opções disponíveis de filtros |
| `GET` | `/api/vagas` | Vagas com busca, filtros, ordenação e paginação |
| `GET` | `/api/dados` | Dados completos do dashboard |
| `POST` | `/api/pesquisa` | Iniciar uma pesquisa |
| `GET` | `/api/pesquisa/status` | Consultar o andamento da pesquisa |

Exemplo de consulta:

```text
http://127.0.0.1:5000/api/vagas?estado=MG&fonte=Gupy&pagina=1&por_pagina=10
```

A documentação da API, incluindo parâmetros e exemplos, está em [docs/API.md](docs/API.md).

## Testes automatizados

O projeto conta com quatro conjuntos de testes:

| Arquivo | Foco |
|---|---|
| `tests/test_integracao.py` | API, filtros, deduplicação, publicação e interface |
| `tests/test_robustez.py` | Falhas de coleta, dados incompletos e primeiro acesso |
| `tests/test_areas.py` | Pipeline genérico com diferentes áreas |
| `tests/test_seguranca.py` | Validações, proteção de rotas e exibição segura |

Execute:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

**Resultado mais recente informado no ambiente de desenvolvimento:** 68 testes executados em 1,085 s, sem falhas ou erros, após a reorganização das pastas. Em uma instalação nova, os testes que verificam uma base real em `dados/` podem ser pulados (`skipped`) se não existir uma coleta anterior. Os demais usam dados simulados e não precisam consultar os sites de vagas.

Opcionalmente, execute o benchmark local:

```powershell
python scripts/benchmark_desempenho.py
```

Detalhes em [docs/TESTES.md](docs/TESTES.md).

## Limitações e cuidados

- Os anúncios são fornecidos por plataformas externas: páginas, formatos, restrições de acesso e vagas podem mudar sem aviso.
- A existência de um link não garante que a vaga ainda esteja disponível ou aberta para inscrição.
- A deduplicação usa regras conservadoras e pode manter anúncios semelhantes quando não há evidências suficientes para unificá-los.
- Dados ausentes não devem ser interpretados como bolsa de R$ 0,00 ou como informação comprovadamente negativa.
- Os indicadores refletem os anúncios efetivamente obtidos, **não** o universo total de vagas do mercado.
- A versão local (`python app.py`) é destinada ao computador do desenvolvedor. A versão pública (`app_publico.py`) usa sessões por visitante e limites de pesquisa; o plano gratuito não oferece armazenamento permanente e não deve ser tratado como serviço crítico ou altamente escalável.
- Respeite as condições de uso e as limitações técnicas de cada plataforma ao executar coletas.

## Documentação adicional

- [Arquitetura e fluxo de dados](docs/ARQUITETURA.md)
- [Referência da API](docs/API.md)
- [Testes e desempenho](docs/TESTES.md)
- [Checklist para publicar no GitHub](docs/PUBLICACAO_GITHUB.md)

## Estado do projeto

O pipeline de coleta, padronização, deduplicação, análise e visualização está implementado. A suíte local de 68 testes passou na etapa de validação, e a versão pública está implantada no Render. O foco atual é acompanhar a estabilidade da hospedagem e manter os coletores conforme as plataformas evoluírem.

> Este projeto não tem vínculo oficial com Gupy, InfoJobs ou Super Estágios. Os nomes das plataformas identificam exclusivamente as fontes consultadas.
