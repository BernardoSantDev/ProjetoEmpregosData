# Checklist de publicação no GitHub

## 1. Revisar os arquivos

Confirme se os arquivos abaixo estão na raiz do repositório:

- `README.md`, `requirements.txt`, `.gitignore`;
- `app.py`, `main.py`, `pesquisa_web.py`, três coletores, `padronizar.py`, `deduplicar.py`, `analise.py`;
- `templates/index.html`, `static/css/style.css`, `static/js/charts.js`, `table.js`, `search.js`;
- `tests/test_integracao.py`, `tests/test_robustez.py`, `tests/test_areas.py`, `tests/test_seguranca.py`;
- `scripts/benchmark_desempenho.py`;
- as pastas `docs/` e `.github/workflows/`.

Os códigos legados foram retirados do índice Git; a pasta `legado/` deve continuar ignorada se for mantida como backup local.

## 2. Não publicar arquivos locais

A pasta `dados/`, o ambiente virtual `.venv/`, caches, credenciais e arquivos temporários devem permanecer fora do repositório. O `.gitignore` impede **novos arquivos ignorados** de serem adicionados, mas não remove arquivos já rastreados.

Verifique:

```powershell
git status
git ls-files dados
git ls-files .venv
```

Se algum arquivo confidencial, de dados locais ou do ambiente virtual já estiver sendo rastreado, remova-o apenas do índice, preservando a cópia local:

```powershell
git rm -r --cached dados
```

Execute o comando acima **somente se** `git ls-files dados` mostrar arquivos rastreados. Para arquivos rastreados individualmente, utilize `git rm --cached CAMINHO_DO_ARQUIVO`. Se credenciais reais foram publicadas, removê-las do commit atual não basta: revogue ou substitua as credenciais e avalie a limpeza do histórico.

## 3. Instalar e testar

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -p "test_*.py" -v
python app.py
```

Acesse `http://127.0.0.1:5000` e verifique o formulário, os gráficos e a tabela.

## 4. Revisar e registrar o commit

```powershell
git status
git diff -- README.md requirements.txt .gitignore
git add -A -- README.md requirements.txt .gitignore docs/ .github/workflows/tests.yml tests/ scripts/ legado/ test_integracao.py test_robustez.py test_areas.py test_seguranca.py benchmark_desempenho.py
# Confira os arquivos preparados antes do commit
git diff --cached --stat
git diff --cached --name-status
git commit -m "refactor: organiza testes e documentacao do projeto"
git push
```

Use os comandos de commit apenas depois de conferir o `git diff --cached`. Não há necessidade de apagar os dados locais. O GitHub Actions é executado após o push, mas seu resultado deve ser verificado na aba **Actions**.

Use `git branch --show-current` para conferir a branch; `git push` utiliza as configurações da branch atual quando já existe upstream. Caso ainda não exista, execute `git push -u origin NOME_DA_BRANCH`.

## 5. Informações de apresentação

No GitHub, edite a descrição do repositório para algo como:

> Observatório de Estágios | Coleta automatizada de vagas, deduplicação, análise de dados e dashboard interativo com Python, pandas e Flask.

Sugestões de tópicos (topics): `python`, `data-analysis`, `web-scraping`, `pandas`, `flask`, `dashboard`, `internships`, `data-cleaning`, `unittest`.

Se quiser incluir captura de tela, crie uma imagem **do dashboard funcionando com dados públicos não sensíveis**, adicione-a ao repositório em `assets/` e insira um link relativo no README. O pacote inicial não inventa screenshots nem URLs do repositório.

## 6. Limitações de publicação

- O dashboard roda localmente; não há URL pública implantada por padrão.
- Não publique diretamente o servidor de desenvolvimento Flask na internet.
- Não marque o projeto como oficialmente associado às plataformas coletadas.
- Não escolha uma licença sem confirmar o regime de uso desejado. Sem `LICENSE`, não se deve presumir uma licença permissiva.
- Mantenha a documentação e os testes alinhados com cada mudança nos coletores e nas rotas.
