# Testes automatizados e desempenho

## Executar a suíte completa

Com o ambiente virtual ativado e as dependências instaladas:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Na etapa de validação local do projeto, a execução retornou:

```text
Ran 68 tests in 1.085s

OK
```

Essa saída registra **uma execução específica no ambiente de desenvolvimento**, não uma garantia de que todas as versões futuras produzirão o mesmo resultado.

## Organização

| Conjunto | Casos | Objetivo |
|---|---:|---|
| `tests/test_integracao.py` | 23 | API, filtros, tabela, deduplicação, rastreabilidade, publicação e interface |
| `tests/test_robustez.py` | 14 | Ausência de dados, falhas de coleta e preservação de resultados |
| `tests/test_areas.py` | 14 | Administração, Engenharia, Psicologia e Ciência de Dados com dados simulados |
| `tests/test_seguranca.py` | 17 | Entradas inválidas, origem das requisições, rotas e exibição segura |
| **Total** | **68** | **Validação automatizada local** |

A maioria dos testes utiliza `unittest.mock` e pastas temporárias. Eles não precisam realizar scraping real e foram preparados para não sobrescrever a pesquisa atual.

O teste de sintaxe de JavaScript utiliza o Node.js se estiver disponível; caso contrário, ele é pulado (`skipped`). Dois testes de integridade de arquivos reais também podem ser pulados quando `dados/` ainda não existe.

### Rodar um conjunto isoladamente

```powershell
python -m unittest discover -s tests -p "test_seguranca.py" -v
python -m unittest discover -s tests -p "test_areas.py" -v
```

### Verificar sintaxe do backend

```powershell
python -m py_compile app.py main.py pesquisa_web.py analise.py padronizar.py deduplicar.py
```

## Benchmark

A ferramenta `scripts/benchmark_desempenho.py` mede o tempo de respostas da API, geração de indicadores e deduplicação com dados locais:

```powershell
python scripts/benchmark_desempenho.py
```

Resultados informados pelo desenvolvedor após mover o benchmark para `scripts/`, em uma execução com **104 oportunidades**:

| Operação | Mediana | p95 |
|---|---:|---:|
| Página inicial | 2,61 ms | 3,07 ms |
| Tabela de vagas | 4,65 ms | 6,07 ms |
| Carregamento do CSV | 5,40 ms | 7,78 ms |
| Geração dos indicadores | 52,72 ms | 55,96 ms |
| Deduplicação | 173,73 ms | 192,04 ms |

Esses números são **medidas locais**, com um conjunto de dados específico. Não representam latência de rede, tempo total das coletas externas nem desempenho em produção com muitos usuários.

## Testes manuais úteis

1. Abrir a página sem arquivos de dados: o formulário de pesquisa deve continuar disponível.
2. Iniciar uma pesquisa por uma área real: o loading deve aparecer durante a execução.
3. Confirmar se os indicadores e os links correspondem à área pesquisada.
4. Validar o comportamento de uma fonte indisponível: a aplicação não deve publicar resultado incompleto sem os arquivos essenciais.
5. Verificar se a tabela e os gráficos mostram contagens coerentes; anúncios e oportunidades únicas são métricas diferentes.
6. Conferir `git status` antes do commit para não enviar os resultados locais em `dados/`.

Os testes automatizados validam a lógica e as proteções específicas implementadas; não substituem a verificação da qualidade dos anúncios reais, nem uma auditoria de segurança para publicação pública.
