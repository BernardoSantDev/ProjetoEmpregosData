
from pathlib import Path
import json
from collections import Counter
import pandas as pd

PASTA_DADOS = Path(__file__).resolve().parent / "dados"


def carregar_vagas():
    arquivo = PASTA_DADOS / "vagas_unicas.csv"

    if not arquivo.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {arquivo}")

    df = pd.read_csv(
        arquivo,
        encoding="utf-8-sig",
        dtype={"id_unico": "string", "id_fonte": "string"}
    )

    obrigatorias = {
        "id_unico", "area_pesquisada", "fonte",
        "fontes_origem", "qtd_anuncios"
    }

    ausentes = sorted(obrigatorias.difference(df.columns))

    if ausentes:
        raise ValueError(f"Colunas ausentes: {', '.join(ausentes)}")

    if df["id_unico"].isna().any() or df["id_unico"].duplicated().any():
        raise ValueError("Identificadores ausentes ou duplicados.")

    areas = df["area_pesquisada"].dropna().astype(str).str.strip()

    if areas[areas.ne("")].nunique() > 1:
        raise ValueError("O CSV reúne mais de uma área de pesquisa.")

    return df


def nome_area(df):
    areas = df["area_pesquisada"].dropna().astype(str).str.strip()
    areas = areas[areas.ne("")].unique()
    return areas[0] if len(areas) else "Não informada"


def ler_fontes(valor, fonte_padrao):
    fontes = []

    if pd.notna(valor):
        try:
            dados = json.loads(str(valor))
            if isinstance(dados, list):
                fontes = [
                    str(x).strip() for x in dados
                    if str(x).strip()
                ]
        except (ValueError, TypeError):
            pass

    if not fontes and pd.notna(fonte_padrao):
        fontes = [str(fonte_padrao).strip()]

    return sorted(set(f for f in fontes if f))


def calcular_resumo(df):
    anuncios_por_fonte = Counter()
    multiplas_fontes = 0

    for _, vaga in df.iterrows():
        fontes = ler_fontes(
            vaga["fontes_origem"], vaga["fonte"]
        )

        anuncios_por_fonte.update(fontes)

        if len(fontes) > 1:
            multiplas_fontes += 1

    anuncios = pd.to_numeric(
        df["qtd_anuncios"], errors="coerce"
    ).fillna(1).clip(lower=1)

    return {
        "area": nome_area(df),
        "oportunidades": int(len(df)),
        "anuncios": int(anuncios.sum()),
        "oportunidades_multiplas_fontes": multiplas_fontes,
        "por_fonte": dict(anuncios_por_fonte.most_common())
    }


def calcular_localidades(df, limite=10):
    necessarias = {"cidade", "estado"}
    ausentes = sorted(necessarias.difference(df.columns))

    if ausentes:
        raise ValueError(f"Colunas ausentes: {', '.join(ausentes)}")

    dados = df[["cidade", "estado"]].copy()

    for coluna in dados.columns:
        dados[coluna] = (
            dados[coluna]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
            .fillna("Não informado")
        )

    def agrupar(colunas):
        if dados.empty:
            return []

        tabela = (
            dados.groupby(colunas, dropna=False)
            .size()
            .reset_index(name="quantidade")
            .sort_values(
                ["quantidade", *colunas],
                ascending=[False] + [True] * len(colunas)
            )
        )

        tabela["percentual"] = (
            100 * tabela["quantidade"] / len(df)
        ).round(1)

        return tabela.head(limite).to_dict("records")

    return {
        "estados": agrupar(["estado"]),
        "cidades": agrupar(["cidade", "estado"])
    }


def calcular_modalidades(df):
    if "modalidade" not in df.columns:
        raise ValueError("Coluna ausente: modalidade")

    modalidades = (
        df["modalidade"]
        .astype("string")
        .str.strip()
        .replace("", pd.NA)
        .fillna("Não informado")
    )

    if modalidades.empty:
        return []

    contagens = modalidades.value_counts(dropna=False)

    return [
        {
            "modalidade": str(nome),
            "quantidade": int(qtd),
            "percentual": round(qtd / len(df) * 100, 1)
        }
        for nome, qtd in contagens.items()
    ]


if __name__ == "__main__":
    try:
        vagas = carregar_vagas()
        resumo = calcular_resumo(vagas)
        locais = calcular_localidades(vagas)
        modalidades = calcular_modalidades(vagas)

        print("\nETAPA 8.1 - CARREGAMENTO")
        print("Área:", nome_area(vagas))
        print("Registros válidos:", len(vagas))

        print("\nETAPA 8.2 - INDICADORES GERAIS")
        print("Anúncios coletados:", resumo["anuncios"])
        print("Oportunidades únicas:", resumo["oportunidades"])
        print(
            "Presentes em múltiplas fontes:",
            resumo["oportunidades_multiplas_fontes"]
        )

        for fonte, quantidade in resumo["por_fonte"].items():
            print(f"{fonte}: {quantidade}")

        print("\nETAPA 8.3 - LOCALIDADES")
        print("Top 5 estados:")

        for item in locais["estados"][:5]:
            print(
                f"{item['estado']}: {item['quantidade']} "
                f"({item['percentual']}%)"
            )

        print("Top 5 cidades:")

        for item in locais["cidades"][:5]:
            print(
                f"{item['cidade']}/{item['estado']}: "
                f"{item['quantidade']}"
            )

        print("\nETAPA 8.4 - MODALIDADES")

        for item in modalidades:
            print(
                f"{item['modalidade']}: "
                f"{item['quantidade']} "
                f"({item['percentual']}%)"
            )

    except (FileNotFoundError, ValueError, KeyError, pd.errors.EmptyDataError) as erro:
        print(f"Erro na análise: {erro}")
