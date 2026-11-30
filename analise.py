
from pathlib import Path
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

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
        "id_unico", "area_pesquisada",
        "fonte", "fontes_origem", "qtd_anuncios"
    }

    ausentes = sorted(obrigatorias.difference(df.columns))

    if ausentes:
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

    if df["id_unico"].isna().any() or df["id_unico"].duplicated().any():
        raise ValueError("Identificadores únicos ausentes ou duplicados.")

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
            vaga["fontes_origem"],
            vaga["fonte"]
        )

        anuncios_por_fonte.update(fontes)

        if len(fontes) > 1:
            multiplas_fontes += 1

    anuncios = pd.to_numeric(
        df["qtd_anuncios"],
        errors="coerce"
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
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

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
        "",
        "confidencial",
        "empresa confidencial",
        "pagina de carreira",
        "nao informado",
        "nao informada",
        "empresa nao informada",
        "sigilosa",
        "nao divulgada",
        "a divulgar"
    }

    nomes = (
        df["empresa"]
        .astype("string")
        .fillna("")
        .str.strip()
    )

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
        "empresas_distintas": int(len(tabela)),
        "ranking": tabela.head(limite).to_dict("records")
    }


def calcular_bolsas(df):
    necessarias = {
        "bolsa_valor", "bolsa_min",
        "bolsa_max", "salario_texto"
    }

    ausentes = sorted(necessarias.difference(df.columns))

    if ausentes:
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

    valor = pd.to_numeric(
        df["bolsa_valor"], errors="coerce"
    )
    minimo = pd.to_numeric(
        df["bolsa_min"], errors="coerce"
    )
    maximo = pd.to_numeric(
        df["bolsa_max"], errors="coerce"
    )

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
            round(float(referencia.mean()), 2)
            if n else None
        ),
        "mediana_referencia": (
            round(float(referencia.median()), 2)
            if n else None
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

    texto = chave_normalizada(descricao)

    texto = re.sub(
        r"(requisitos e qualificacoes|informacoes adicionais|beneficios)",
        ". ", texto
    )

    ignorar = {
        "saude",
        "area de atuacao",
        "atribuicoes inerentes a area de atuacao",
        "atribuicoes inerentes",
        "rotina",
        "atividades",
        "setor",
        "empresa",
        "area",
        "funcao",
        "cargo",
        "dia a dia"
    }

    achados = set()

    for resultado in PADRAO_COMPETENCIA.finditer(texto):
        trecho = resultado.group(1)

        trecho = re.split(
            r"\b(?:sera(?:o)?\s+(?:(?:um|uma)\s+)?diferencia(?:l|is)|"
            r"para utilizacao|preferencialmente|desejaveis?|"
            r"obrigatorios?|necessarios?)\b",
            trecho,
            maxsplit=1
        )[0]

        for parte in re.split(r"[,;]", trecho):
            termo = " ".join(
                parte.split()
            ).strip(" -()[]")

            termo = re.split(
                r"\s+e\s+facilidade\b",
                termo,
                maxsplit=1
            )[0]

            termo = re.sub(
                r"\s*\([^)]*$",
                "",
                termo
            ).strip(" -()[]")

            if (
                3 <= len(termo) <= 65
                and 1 <= len(termo.split()) <= 7
                and termo not in ignorar
                and not termo.startswith((
                    "atribuicoes inerentes",
                    "atividades inerentes",
                    "visao e valores",
                    "especialmente "
                ))
                and not termo.endswith((
                    "area de atuacao",
                    "da empresa",
                    "do cargo"
                ))
            ):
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
        "sem_descricao": int(len(df) - com_descricao),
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
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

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

        contagem = (
            serie.fillna("Não informado")
            .value_counts()
        )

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
        "vagas_sem_cursos": int(len(df) - com_cursos),
        "cursos_distintos": len(contador_cursos),
        "ranking_cursos": ranking,
        "escolaridade": distribuicao("escolaridade"),
        "experiencia": distribuicao("experiencia")
    }


def calcular_temporal(df, referencia=None):
    obrigatorias = {"data_publicacao", "prazo_inscricao"}
    ausentes = sorted(obrigatorias.difference(df.columns))

    if ausentes:
        raise ValueError(
            f"Colunas ausentes: {', '.join(ausentes)}"
        )

    hoje = (
        pd.Timestamp(
            datetime.now(ZoneInfo("America/Sao_Paulo")).date()
        )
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
        hoje - pd.Timedelta(days=7),
        hoje
    )

    ultimos_30 = publicacoes.between(
        hoje - pd.Timedelta(days=30),
        hoje
    )

    ate_7 = prazos.between(
        hoje,
        hoje + pd.Timedelta(days=7)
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
            {
                "mes": mes,
                "quantidade": int(qtd)
            }
            for mes, qtd in meses.items()
        ],
        "cobertura_por_fonte": por_fonte
    }


def gerar_dados_dashboard(df, salvar=True):
    campos = [
        "id_unico",
        "titulo",
        "empresa",
        "cidade",
        "estado",
        "modalidade",
        "salario_texto",
        "bolsa_valor",
        "bolsa_min",
        "bolsa_max",
        "descricao",
        "url",
        "fonte",
        "cursos",
        "escolaridade",
        "experiencia",
        "data_publicacao",
        "prazo_inscricao",
        "classificacao_estagio",
        "compatibilidade_area",
        "revisao_necessaria"
    ]

    disponiveis = [
        campo for campo in campos
        if campo in df.columns
    ]

    vagas = json.loads(
        df[disponiveis].to_json(
            orient="records",
            force_ascii=False
        )
    )

    for vaga, (_, linha) in zip(vagas, df.iterrows()):
        vaga["fontes_origem"] = ler_fontes(
            linha.get("fontes_origem"),
            linha.get("fonte")
        )

        urls = linha.get("urls_origem")

        try:
            origens = (
                json.loads(urls)
                if pd.notna(urls) else []
            )
        except (ValueError, TypeError):
            origens = []

        if not isinstance(origens, list):
            origens = []

        url_principal = linha.get("url")

        if pd.notna(url_principal) and str(url_principal).strip():
            origens.insert(0, str(url_principal).strip())

        vaga["urls_origem"] = list(dict.fromkeys(
            str(url)
            for url in origens
            if isinstance(url, str) and url.strip()
        ))

    resultado = {
        "metadados": {
            "area": nome_area(df),
            "gerado_em": datetime.now(
                ZoneInfo("America/Sao_Paulo")
            ).isoformat(timespec="seconds"),
            "total_oportunidades": len(df),
            "origem": "vagas_unicas.csv"
        },
        "resumo": calcular_resumo(df),
        "localidades": calcular_localidades(df, limite=1000),
        "modalidades": calcular_modalidades(df),
        "empresas": calcular_empresas(df, limite=1000),
        "bolsas": calcular_bolsas(df),
        "competencias": calcular_competencias(df, limite=100),
        "formacao": calcular_formacao(df, limite=1000),
        "temporal": calcular_temporal(df),
        "vagas": vagas
    }

    if salvar:
        destino = PASTA_DADOS / "dashboard_dados.json"

        destino.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        destino.write_text(
            json.dumps(
                resultado,
                ensure_ascii=False,
                indent=2
            ),
            encoding="utf-8"
        )

        print(f"JSON do dashboard: {destino}")

    return resultado


if __name__ == "__main__":
    try:
        vagas = carregar_vagas()
        dados = gerar_dados_dashboard(vagas)

        print("\nETAPA 8.10 - DADOS PARA O DASHBOARD")
        print("Área:", dados["metadados"]["area"])
        print("Anúncios:", dados["resumo"]["anuncios"])
        print(
            "Oportunidades únicas:",
            dados["resumo"]["oportunidades"]
        )
        print(
            "Empresas identificadas:",
            dados["empresas"]["empresas_distintas"]
        )
        print(
            "Com valor de bolsa:",
            dados["bolsas"]["com_valor"]
        )
        print(
            "Com descrição:",
            dados["competencias"]["com_descricao"]
        )
        print(
            "Com data de publicação:",
            dados["temporal"]["com_publicacao"]
        )
        print(
            "Registros enviados ao JSON:",
            len(dados["vagas"])
        )

    except (
        FileNotFoundError,
        ValueError,
        KeyError,
        TypeError,
        pd.errors.EmptyDataError
    ) as erro:
        print(f"Erro na análise: {erro}")
