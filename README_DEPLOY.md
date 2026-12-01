# Publicação pública do Observatório no Render

Esta configuração publica o aplicativo Flask em `app_publico.py` e preserva `app.py` para uso local.

## 1. Criar o serviço

- Integre as alterações com a branch principal `coletor` do repositório `BernardoSantDev/ProjetoEmpregosData`.
- Acesse o Render, clique em **New > Blueprint**, selecione o repositório e leia o arquivo `render.yaml`.
- A opção pré-configurada é **Free**, sem disco permanente. Confirme os recursos selecionados e só aceite custos caso opte por um plano pago.
- Clique para criar o serviço. O Render instalará o `requirements.txt`, gerará o segredo de sessão e executará o Gunicorn.
- Abra o endereço `https://...onrender.com` fornecido no Render após o deploy ficar **Live**.

## 2. Como funciona a versão pública

- Cada navegador possui um identificador de visitante armazenado em um cookie assinado.
- Pesquisa, resultados, indicadores e filtros pertencem ao visitante que iniciou a coleta.
- O sistema limita a **1 pesquisa simultânea** global e aplica limites por sessão, conexão e global por hora.
- O token CSRF é enviado pelo JavaScript antes de iniciar uma coleta.
- O processo de scraping ocorre isolado e tem limite de 20 minutos.
- Uma pesquisa com erro preserva os dados anteriores daquele visitante.
- O endpoint `/health` informa se a aplicação inicializou.

## 3. Limitações do modo Free

- O Render suspende instâncias Free quando ficam 15 minutos sem receber tráfego, causando inicialização lenta na próxima visita.
- O armazenamento local Free é efêmero: **SQLite e CSV/JSON das pesquisas são perdidos** em suspensões, reinicializações ou redeploys.
- O serviço pode não ter recursos suficientes para executar coletas longas, especialmente ao consultar todas as plataformas; monitore os logs.
- Não há garantia de estabilidade ou permanência de dados no modo Free. Para uso contínuo, considere instância paga com disco persistente ou fila de jobs e banco gerenciado.
- As coletas de plataformas externas podem ser limitadas ou bloqueadas independentemente da hospedagem.

## 4. Configuração de produção persistente (opcional e paga)

No Render, faça upgrade para um plano compatível com Persistent Disk e anexe um disco montado em `/var/data`. Depois altere `OBSERVATORIO_STORAGE_DIR=/var/data/observatorio-publico`. **Não anexe disco na modalidade gratuita**, que não suporta a função.

## 5. Segurança e operação

- Não publique o valor de `PUBLIC_SECRET_KEY` no GitHub; mantenha-o na área de variáveis de ambiente do Render.
- Mantenha uma única instância e **1 worker Gunicorn** nesta arquitetura baseada em SQLite e tarefas locais.
- Monitore métricas e logs de consumo, falhas na coleta e respostas HTTP 429.
- Os limites padrão são 6 pesquisas/hora global, 2/hora por sessão, 3/hora por IP, com intervalo mínimo de 10 minutos por sessão.
- Os dados produzidos são derivados de anúncios públicos, mas valide termos de uso de cada fonte antes de ampliar a escala.
- Para atender tráfego significativo, migre o processamento para fila e worker separado com banco gerenciado; esta configuração é adequada a uma demonstração pública de portfólio, não a um serviço comercial em escala.

## 6. Testes

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Teste local da versão pública (PowerShell, usando um segredo apenas para desenvolvimento):

```powershell
$env:PUBLIC_SECRET_KEY = "substitua-por-uma-string-aleatoria-com-mais-de-32-caracteres"
$env:PUBLIC_COOKIE_SECURE = "0"
$env:OBSERVATORIO_STORAGE_DIR = "$env:TEMP\observatorio-publico-teste"
python -m pip install -r requirements.txt
python -m flask --app app_publico run --port 5001
```

Abra http://127.0.0.1:5001 e execute uma pesquisa. Para testar isolamento, abra outra janela em modo anônimo.
