
from pathlib import Path
import json
import re
import unicodedata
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
        raise ValueError("O CSV reúne mais de uma área.")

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
                    str(x).strip()
                    for x in dados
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
            "percentual": round(100 * qtd / len(df), 1)
        }
        for nome, qtd in contagens.items()
    ]


def chave_normalizada(valor):
    if pd.isna(valor):
        return ""

    texto = unicodedata.normalize(
        "NFKD", str(valor).casefold()
    )

    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )

    return " ".join(texto.split())


def calcular_empresas(df, limite=10):
    if "empresa" not in df.columns:
        raise ValueError("Coluna ausente: empresa")

    genericas = {
        "", "confidencial", "empresa confidencial",
        "pagina de carreira", "nao informado",
        "nao informada", "empresa nao informada",
        "sigilosa", "nao divulgada", "a divulgar"
    }

    nomes = df["empresa"].astype("string").fillna("").str.strip()
    chaves = nomes.map(chave_normalizada)
    identificado = ~chaves.isin(genericas)

    conhecidos = pd.DataFrame({
        "chave": chaves[identificado],
        "empresa": nomes[identificado]
    })

    if conhecidos.empty:
        return {
            "com_empresa_identificada": 0,
            "sem_empresa_identificada": len(df),
            "empresas_distintas": 0,
            "ranking": []
        }

    tabela = (
        conhecidos.groupby("chave", sort=False)
        .agg(
            quantidade=("empresa", "size"),
            empresa=("empresa", "first")
        )
        .reset_index(drop=True)
        .sort_values(
            ["quantidade", "empresa"],
            ascending=[False, True]
        )
    )

    tabela["percentual"] = (
        100 * tabela["quantidade"] / len(df)
    ).round(1)

    return {
        "com_empresa_identificada": int(identificado.sum()),
        "sem_empresa_identificada": int((~identificado).sum()),
        "empresas_distintas": len(tabela),
        "ranking": tabela.head(limite).to_dict("records")
    }


def calcular_bolsas(df):
    necessarias = {
        "bolsa_valor", "bolsa_min",
        "bolsa_max", "salario_texto"
    }

    ausentes = sorted(necessarias.difference(df.columns))

    if ausentes:
        raise ValueError(f"Colunas ausentes: {', '.join(ausentes)}")

    valor = pd.to_numeric(df["bolsa_valor"], errors="coerce")
    minimo = pd.to_numeric(df["bolsa_min"], errors="coerce")
    maximo = pd.to_numeric(df["bolsa_max"], errors="coerce")

    valor = valor.where(valor > 0)
    minimo = minimo.where(minimo > 0)
    maximo = maximo.where(maximo > 0)

    eh_faixa = (
        minimo.notna()
        & maximo.notna()
        & (maximo > minimo)
    )

    referencia = valor.copy()

    referencia = referencia.fillna(
        minimo.where(minimo.eq(maximo))
    )

    referencia = referencia.where(
        ~eh_faixa, (minimo + maximo) / 2
    )

    com_valor = referencia.notna()

    texto = (
        df["salario_texto"]
        .fillna("")
        .astype(str)
        .str.casefold()
        .str.strip()
    )

    a_combinar = (
        ~com_valor
        & texto.str.contains("a combinar", regex=False)
    )

    nao_informado = ~com_valor & texto.eq("")
    outros = ~com_valor & ~a_combinar & ~nao_informado

    labels = [
        "Até R$ 700",
        "R$ 700,01 a R$ 1.000",
        "R$ 1.000,01 a R$ 1.500",
        "R$ 1.500,01 a R$ 2.000",
        "Acima de R$ 2.000"
    ]

    distribuicao = pd.cut(
        referencia.dropna(),
        bins=[0, 700, 1000, 1500, 2000, float("inf")],
        labels=labels,
        include_lowest=True
    ).value_counts(sort=False)

    n = int(com_valor.sum())

    menor = pd.concat([
        valor.where(~eh_faixa),
        minimo.where(eh_faixa)
    ]).min()

    maior = pd.concat([
        valor.where(~eh_faixa),
        maximo.where(eh_faixa)
    ]).max()

    return {
        "total": len(df),
        "com_valor": n,
        "valor_fixo": int((com_valor & ~eh_faixa).sum()),
        "valor_em_faixa": int((com_valor & eh_faixa).sum()),
        "a_combinar": int(a_combinar.sum()),
        "nao_informado": int(nao_informado.sum()),
        "outros_sem_valor": int(outros.sum()),
        "media_referencia": (
            round(float(referencia.mean()), 2) if n else None
        ),
        "mediana_referencia": (
            round(float(referencia.median()), 2) if n else None
        ),
        "menor_valor_anunciado": (
            float(menor) if pd.notna(menor) else None
        ),
        "maior_valor_anunciado": (
            float(maior) if pd.notna(maior) else None
        ),
        "distribuicao": [
            {
                "faixa": str(faixa),
                "quantidade": int(qtd),
                "percentual": (
                    round(100 * qtd / n, 1) if n else 0
                )
            }
            for faixa, qtd in distribuicao.items()
        ]
    }


def formatar_moeda(valor):
    if valor is None:
        return "Não disponível"

    return (
        "R$ " + f"{valor:,.2f}"
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )


PADRAO_COMPETENCIA = re.compile(
    r"\b(?:conhecimentos?\s+(?:basicos?\s+)?(?:em|de|sobre)|"
    r"dominio\s+(?:de|em)|experiencia\s+(?:previa\s+)?(?:com|em|na|no)|"
    r"familiaridade\s+(?:com|em)|habilidades?\s+(?:com|em|para)|"
    r"nocoes\s+(?:de|em)|proficiencia\s+(?:em|com)|"
    r"vivencia\s+(?:em|com))\s+([^.;:!?\n]{3,100})",
    flags=re.IGNORECASE
)


def extrair_competencias(descricao):
    if pd.isna(descricao) or not str(descricao).strip():
        return set()

    texto = unicodedata.normalize(
        "NFKD", str(descricao).casefold()
    )

    texto = "".join(
        c for c in texto
        if not unicodedata.combining(c)
    )

    texto = re.sub(
        r"(requisitos e qualificacoes|informacoes adicionais|beneficios)",
        ". ",
        texto
    )

    achados = set()

    for resultado in PADRAO_COMPETENCIA.finditer(texto):
        trecho = resultado.group(1).strip(" -()[]")

        for fragmento in re.split(r"[,;]", trecho):
            fragmento = re.split(
                r"\b(?:necessari[oa]s?|desejaveis?|obrigatori[oa]s?|preferencialmente)\b",
                fragmento,
                maxsplit=1
            )[0]

            termo = " ".join(
                fragmento.split()
            ).strip(" -()[]")

            palavras = termo.split()

            if 4 <= len(termo) <= 70 and 1 <= len(palavras) <= 8:
                achados.add(termo)

    return achados


def calcular_competencias(df, limite=20):
    if "descricao" not in df.columns:
        raise ValueError("Coluna ausente: descricao")

    descricoes = (
        df["descricao"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    com_descricao = int(descricoes.ne("").sum())
    frequencias = Counter()
    com_mencoes = 0

    for descricao in descricoes:
        termos = extrair_competencias(descricao)
        frequencias.update(termos)

        if termos:
            com_mencoes += 1

    return {
        "com_descricao": com_descricao,
        "sem_descricao": len(df) - com_descricao,
        "vagas_com_mencoes": com_mencoes,
        "ranking": [
            {
                "termo": termo,
                "vagas": qtd,
                "percentual": (
                    round(100 * qtd / com_descricao, 1)
                    if com_descricao else 0
                )
            }
            for termo, qtd in frequencias.most_common(limite)
        ]
    }


def calcular_formacao(df, limite=20):
    necessarias = {"cursos", "escolaridade", "experiencia"}
    ausentes = sorted(necessarias.difference(df.columns))

    if ausentes:
        raise ValueError(f"Colunas ausentes: {', '.join(ausentes)}")

    contador_cursos = Counter()
    exemplos = {}
    com_cursos = 0

    for valor in df["cursos"].fillna("").astype(str):
        cursos = [
            parte.strip()
            for parte in re.split(r"[,;|]", valor)
            if parte.strip()
        ]

        chaves = set()

        for curso in cursos:
            chave = chave_normalizada(curso)

            if chave and chave not in chaves:
                chaves.add(chave)
                exemplos.setdefault(chave, curso)

        if chaves:
            com_cursos += 1
            contador_cursos.update(chaves)

    def distribuicao(campo):
        serie = (
            df[campo]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

        contagem = serie.fillna("Não informado").value_counts()

        return [
            {
                campo: str(nome),
                "quantidade": int(qtd),
                "percentual": (
                    round(100 * qtd / len(df), 1)
                    if len(df) else 0
                )
            }
            for nome, qtd in contagem.items()
        ]

    ranking = [
        {
            "curso": exemplos[chave],
            "quantidade": qtd,
            "percentual": (
                round(100 * qtd / len(df), 1)
                if len(df) else 0
            )
        }
        for chave, qtd in contador_cursos.most_common(limite)
    ]

    return {
        "vagas_com_cursos": com_cursos,
        "vagas_sem_cursos": len(df) - com_cursos,
        "cursos_distintos": len(contador_cursos),
        "ranking_cursos": ranking,
        "escolaridade": distribuicao("escolaridade"),
        "experiencia": distribuicao("experiencia")
    }


def calcular_temporal(df, referencia=None):
    obrigatorias = {"data_publicacao", "prazo_inscricao"}
    ausentes = sorted(obrigatorias.difference(df.columns))

    if ausentes:
        raise ValueError(f"Colunas ausentes: {', '.join(ausentes)}")

    hoje = (
        pd.Timestamp.now().normalize()
        if referencia is None
        else pd.Timestamp(referencia).normalize()
    )

    publicacoes = pd.to_datetime(
        df["data_publicacao"],
        errors="coerce",
        format="mixed",
        dayfirst=True
    ).dt.normalize()

    prazos = pd.to_datetime(
        df["prazo_inscricao"],
        errors="coerce",
        format="mixed",
        dayfirst=True
    ).dt.normalize()

    meses = (
        publicacoes.dropna()
        .dt.to_period("M")
        .astype(str)
        .value_counts()
        .sort_index()
    )

    ultimos_7 = publicacoes.between(
        hoje - pd.Timedelta(days=7), hoje
    )

    ultimos_30 = publicacoes.between(
        hoje - pd.Timedelta(days=30), hoje
    )

    ate_7 = prazos.between(
        hoje, hoje + pd.Timedelta(days=7)
    )

    entre_8_e_30 = prazos.between(
        hoje + pd.Timedelta(days=8),
        hoje + pd.Timedelta(days=30)
    )

    alem_30 = prazos.gt(
        hoje + pd.Timedelta(days=30)
    )

    por_fonte = (
        df.assign(
            publicacao_disponivel=publicacoes.notna(),
            prazo_disponivel=prazos.notna()
        )
        .groupby("fonte", dropna=False)
        .agg(
            oportunidades=("fonte", "size"),
            com_publicacao=("publicacao_disponivel", "sum"),
            com_prazo=("prazo_disponivel", "sum")
        )
        .reset_index()
        .to_dict("records")
    )

    return {
        "data_referencia": hoje.strftime("%d/%m/%Y"),
        "com_publicacao": int(publicacoes.notna().sum()),
        "sem_publicacao": int(publicacoes.isna().sum()),
        "publicadas_ultimos_7_dias": int(ultimos_7.sum()),
        "publicadas_ultimos_30_dias": int(ultimos_30.sum()),
        "publicacoes_futuras": int(publicacoes.gt(hoje).sum()),
        "com_prazo": int(prazos.notna().sum()),
        "sem_prazo": int(prazos.isna().sum()),
        "prazo_encerrado": int(prazos.lt(hoje).sum()),
        "prazo_hoje": int(prazos.eq(hoje).sum()),
        "prazo_proximos_7_dias": int(ate_7.sum()),
        "prazo_8_a_30_dias": int(entre_8_e_30.sum()),
        "prazo_mais_30_dias": int(alem_30.sum()),
        "publicacoes_por_mes": [
            {"mes": mes, "quantidade": int(qtd)}
            for mes, qtd in meses.items()
        ],
        "cobertura_por_fonte": por_fonte
    }


if __name__ == "__main__":
    try:
        vagas = carregar_vagas()
        resumo = calcular_resumo(vagas)
        locais = calcular_localidades(vagas)
        modalidades = calcular_modalidades(vagas)
        empresas = calcular_empresas(vagas)
        bolsas = calcular_bolsas(vagas)
        competencias = calcular_competencias(vagas)
        formacao = calcular_formacao(vagas)
        temporal = calcular_temporal(vagas)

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

        for item in locais["estados"][:5]:
            print(
                f"{item['estado']}: {item['quantidade']} "
                f"({item['percentual']}%)"
            )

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

        print("\nETAPA 8.5 - EMPRESAS")
        print(
            "Com empresa identificada:",
            empresas["com_empresa_identificada"]
        )
        print(
            "Sem empresa identificada:",
            empresas["sem_empresa_identificada"]
        )
        print("Empresas distintas:", empresas["empresas_distintas"])

        for item in empresas["ranking"]:
            print(
                f"{item['empresa']}: "
                f"{item['quantidade']} "
                f"({item['percentual']}%)"
            )

        print("\nETAPA 8.6 - BOLSAS")
        print("Com valor numérico:", bolsas["com_valor"])
        print("Fixo:", bolsas["valor_fixo"])
        print("Em faixa:", bolsas["valor_em_faixa"])
        print("A combinar:", bolsas["a_combinar"])
        print("Não informado:", bolsas["nao_informado"])
        print("Outros sem valor:", bolsas["outros_sem_valor"])
        print(
            "Média de referência:",
            formatar_moeda(bolsas["media_referencia"])
        )
        print(
            "Mediana de referência:",
            formatar_moeda(bolsas["mediana_referencia"])
        )
        print(
            "Menor valor:",
            formatar_moeda(bolsas["menor_valor_anunciado"])
        )
        print(
            "Maior valor:",
            formatar_moeda(bolsas["maior_valor_anunciado"])
        )

        for item in bolsas["distribuicao"]:
            print(
                f"{item['faixa']}: "
                f"{item['quantidade']} "
                f"({item['percentual']}%)"
            )

        print("\nETAPA 8.7 - COMPETÊNCIAS")
        print("Com descrição:", competencias["com_descricao"])
        print("Sem descrição:", competencias["sem_descricao"])
        print("Com menções:", competencias["vagas_com_mencoes"])

        for item in competencias["ranking"][:10]:
            print(f"{item['termo']}: {item['vagas']} vagas")

        print("\nETAPA 8.8 - FORMAÇÃO")
        print("Com lista de cursos:", formacao["vagas_com_cursos"])
        print("Sem lista de cursos:", formacao["vagas_sem_cursos"])
        print("Cursos distintos:", formacao["cursos_distintos"])

        print("\nTOP CURSOS")
        for item in formacao["ranking_cursos"][:10]:
            print(
                f"{item['curso']}: "
                f"{item['quantidade']} vagas"
            )

        print("\nESCOLARIDADE")
        for item in formacao["escolaridade"]:
            print(
                f"{item['escolaridade']}: "
                f"{item['quantidade']}"
            )

        print("\nEXPERIÊNCIA")
        for item in formacao["experiencia"]:
            print(
                f"{item['experiencia']}: "
                f"{item['quantidade']}"
            )

        print("\nETAPA 8.9 - ANÁLISE TEMPORAL")
        print("Data de referência:", temporal["data_referencia"])
        print("Com data de publicação:", temporal["com_publicacao"])
        print("Sem data de publicação:", temporal["sem_publicacao"])
        print(
            "Publicadas nos últimos 7 dias:",
            temporal["publicadas_ultimos_7_dias"]
        )
        print(
            "Publicadas nos últimos 30 dias:",
            temporal["publicadas_ultimos_30_dias"]
        )
        print("Com prazo informado:", temporal["com_prazo"])
        print("Sem prazo informado:", temporal["sem_prazo"])
        print("Prazo encerrado:", temporal["prazo_encerrado"])
        print("Prazo termina hoje:", temporal["prazo_hoje"])
        print(
            "Prazo em até 7 dias:",
            temporal["prazo_proximos_7_dias"]
        )
        print(
            "Prazo entre 8 e 30 dias:",
            temporal["prazo_8_a_30_dias"]
        )
        print(
            "Prazo em mais de 30 dias:",
            temporal["prazo_mais_30_dias"]
        )

        print("\nPUBLICAÇÕES POR MÊS")
        for item in temporal["publicacoes_por_mes"]:
            print(f"{item['mes']}: {item['quantidade']}")

        print("\nCOBERTURA DE DATAS POR FONTE")
        for item in temporal["cobertura_por_fonte"]:
            print(
                f"{item['fonte']}: "
                f"{item['com_publicacao']}/{item['oportunidades']} publicações; "
                f"{item['com_prazo']}/{item['oportunidades']} prazos"
            )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        json.JSONDecodeError,
        pd.errors.EmptyDataError
    ) as erro:
        print(f"Erro na análise: {erro}")
