
from pathlib import Path
import json
import pandas as pd


PASTA_DADOS = Path(__file__).resolve().parent / "dados"


def carregar_vagas():
    arquivo = PASTA_DADOS / "vagas_unicas.csv"

    if not arquivo.exists():
        raise FileNotFoundError(
            f"Arquivo não encontrado: {arquivo}"
        )

    df = pd.read_csv(
        arquivo,
        encoding="utf-8-sig",
        dtype={"id_unico": "string"}
    )

    colunas = [
        "id_unico",
        "area_pesquisada",
        "fonte",
        "fontes_origem",
        "qtd_anuncios"
    ]

    ausentes = [
        coluna for coluna in colunas
        if coluna not in df.columns
    ]

    if ausentes:
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

    if df["id_unico"].duplicated().any():
        raise ValueError(
            "O arquivo possui IDs internos repetidos."
        )

    return df


def calcular_resumo(df):
    areas = df["area_pesquisada"].dropna().unique()

    if len(areas) > 1:
        raise ValueError(
            "O arquivo contém dados de mais de uma pesquisa."
        )

    fontes = (
        df["fontes_origem"]
        .dropna()
        .apply(json.loads)
        .explode()
    )

    anuncios = pd.to_numeric(
        df["qtd_anuncios"],
        errors="coerce"
    ).fillna(1)

    return {
        "area": areas[0] if len(areas) else "Não informada",
        "oportunidades": len(df),
        "anuncios": int(anuncios.sum()),
        "por_fonte": fontes.value_counts().to_dict()
    }


if __name__ == "__main__":
    try:
        vagas = carregar_vagas()
        resumo = calcular_resumo(vagas)

        print("\nRESUMO DA PESQUISA")
        print(f"Área: {resumo['area']}")
        print(f"Anúncios coletados: {resumo['anuncios']}")
        print(f"Oportunidades únicas: {resumo['oportunidades']}")

        print("\nOportunidades por plataforma:")

        for fonte, quantidade in resumo["por_fonte"].items():
            print(f"{fonte}: {quantidade}")

    except (
        FileNotFoundError,
        ValueError,
        pd.errors.EmptyDataError
    ) as erro:
        print(f"Erro na análise: {erro}")
