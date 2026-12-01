# API HTTP local

Endereço padrão: `http://127.0.0.1:5000`

A API é disponibilizada pelo Flask em `app.py` e foi desenvolvida para uso local com o próprio dashboard. Os exemplos abaixo descrevem a implementação da etapa final do projeto, sem garantia de compatibilidade com versões antigas.

## Consultas

### `GET /api/status`

Informa o estado da base exibida. Quando nenhuma pesquisa foi feita, retorna `oportunidades: 0`.

```json
{
  "status": "ok",
  "area": "Engenharia",
  "gerado_em": "2026-11-30T20:30:00",
  "oportunidades": 104
}
```

O JSON acima é **ilustrativo**; seus valores dependem da pesquisa real.

### `GET /api/indicadores`

Retorna as agregações de `dashboard_dados.json` sem a lista integral de vagas. Inclui blocos como `metadados`, `resumo`, `localidades`, `modalidades`, `empresas`, `bolsas`, `competencias`, `formacao` e `temporal`.

### `GET /api/filtros`

Retorna listas de estados, cidades (associadas aos seus estados), modalidades e fontes encontradas na base atual.

### `GET /api/vagas`

Retorna oportunidades com busca, filtros, ordenação e paginação. Parâmetros de consulta:

| Parâmetro | Uso | Padrão |
|---|---|---|
| `q` | Texto em título, empresa, cidade, estado e descrição; ignora acentos | Vazio |
| `estado` | Estado exato | Todos |
| `cidade` | Cidade exata | Todas |
| `modalidade` | Modalidade exata | Todas |
| `fonte` | Plataforma de origem | Todas |
| `pagina` | Página, inteiro a partir de 1 | `1` |
| `por_pagina` | Itens por página, inteiro entre 1 e 100 | `10` |
| `ordenar_por` | `titulo`, `empresa`, `cidade`, `estado`, `modalidade`, `fonte`, `bolsa_valor` | `titulo` |
| `ordem` | `asc` ou `desc` | `asc` |

Exemplo:

```text
GET /api/vagas?q=analise&estado=MG&fonte=Gupy&pagina=1&por_pagina=10&ordenar_por=bolsa_valor&ordem=desc
```

A resposta contém `area`, `total`, `pagina`, `por_pagina`, `total_paginas`, `ordenar_por`, `ordem` e `vagas`. Parâmetros de paginação inválidos retornam HTTP **400**.

### `GET /api/dados`

Retorna o JSON integral com as métricas e a lista completa de vagas. Para tabelas paginadas, prefira `GET /api/vagas`.

## Início e acompanhamento de pesquisas

### `POST /api/pesquisa`

Corpo JSON:

```json
{
  "area": "Ciência de Dados",
  "opcao": "4"
}
```

- `area`: texto entre **2 e 80 caracteres**, sem caracteres de controle.
- `opcao`: `"1"` (Gupy), `"2"` (InfoJobs), `"3"` (Super Estágios) ou `"4"` (todas).
- Resposta HTTP **202**: pesquisa iniciada.
- Resposta HTTP **409**: já existe uma pesquisa em andamento.
- Resposta HTTP **400**: parâmetros inválidos.
- Resposta HTTP **415**: conteúdo não enviado como JSON.
- Resposta HTTP **403**: cabeçalho `Origin` de outra origem, quando fornecido.

Exemplo de requisição com PowerShell:

```powershell
$body = @{ area = "Administração"; opcao = "1" } | ConvertTo-Json
Invoke-RestMethod -Uri "http://127.0.0.1:5000/api/pesquisa" -Method Post -Body $body -ContentType "application/json"
```

### `GET /api/pesquisa/status`

Retorna o estado da pesquisa em execução, com campos como `fase`, `area`, `opcao`, `mensagem`, `etapa`, `fonte`, `progresso_atual`, `progresso_total`, `vagas_salvas` e `oportunidades`.

Os estados possíveis incluem `ocioso`, `executando`, `concluido` e `erro`. O progresso numérico depende do suporte da plataforma à contagem de anúncios; em outras etapas, o dashboard utiliza uma indicação animada sem percentual fixo.

## Segurança

O servidor é iniciado apenas no endereço de loopback (`127.0.0.1`) e com `debug=False`. Ele não possui autenticação nem proteção suficiente para ser exposto como API pública na internet. A checagem de `Origin` é apenas uma das validações, não um substituto de autenticação e proteção contra requisições maliciosas.
