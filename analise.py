
from pathlib import Path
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


if __name__ == "__main__":
    try:
        vagas = carregar_vagas()
        print("\nETAPA 8.1 - CARREGAMENTO")
        print("Área:", nome_area(vagas))
        print("Registros válidos:", len(vagas))
    except (FileNotFoundError, ValueError, KeyError, pd.errors.EmptyDataError) as erro:
        print(f"Erro na análise: {erro}")
