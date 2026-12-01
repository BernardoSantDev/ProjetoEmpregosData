from pathlib import Path
import json
import unicodedata
from math import ceil
from datetime import datetime
from threading import Thread, Lock, RLock
from urllib.parse import urlsplit
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)
app.json.ensure_ascii = False

PASTA_DADOS = Path(__file__).resolve().parent / "dados"
ARQUIVO_CSV = PASTA_DADOS / "vagas_unicas.csv"
ARQUIVO_JSON = PASTA_DADOS / "dashboard_dados.json"
TRAVA_DADOS = RLock()
TRAVA_PESQUISA = Lock()
ESTADO_PESQUISA = {
    "fase": "ocioso", "area": "", "opcao": "4",
    "mensagem": "Nenhuma nova pesquisa iniciada.",
    "oportunidades": None, "iniciada_em": None,
    "etapa": "", "fonte": "", "progresso_atual": 0,
    "progresso_total": 0, "vagas_salvas": 0
}
CAMPOS_ORDENACAO = {
    "titulo", "empresa", "cidade", "estado",
    "modalidade", "fonte", "bolsa_valor"
}


def dados_iniciais():
    return {
        "metadados": {
            "area": "Nenhuma pesquisa realizada",
            "gerado_em": "",
            "total_oportunidades": 0,
            "origem": ""
        },
        "resumo": {
            "area": "Nenhuma pesquisa realizada",
            "oportunidades": 0,
            "anuncios": 0,
            "oportunidades_multiplas_fontes": 0,
            "por_fonte": {}
        },
        "localidades": {"estados": [], "cidades": []},
        "modalidades": [],
        "empresas": {
            "com_empresa_identificada": 0,
            "sem_empresa_identificada": 0,
            "empresas_distintas": 0,
            "ranking": []
        },
        "bolsas": {
            "total": 0,
            "com_valor": 0,
            "valor_fixo": 0,
            "valor_em_faixa": 0,
            "a_combinar": 0,
            "nao_informado": 0,
            "outros_sem_valor": 0,
            "media_referencia": None,
            "mediana_referencia": None,
            "menor_valor_anunciado": None,
            "maior_valor_anunciado": None,
            "distribuicao": []
        },
        "competencias": {
            "com_descricao": 0,
            "sem_descricao": 0,
            "vagas_com_mencoes": 0,
            "ranking": []
        },
        "formacao": {
            "vagas_com_cursos": 0,
            "vagas_sem_cursos": 0,
            "cursos_distintos": 0,
            "ranking_cursos": [],
            "escolaridade": [],
            "experiencia": []
        },
        "temporal": {
            "com_publicacao": 0,
            "sem_publicacao": 0,
            "com_prazo": 0,
            "sem_prazo": 0,
            "publicacoes_por_mes": [],
            "cobertura_por_fonte": []
        },
        "vagas": []
    }


def carregar_dados():
    with TRAVA_DADOS:
        if not ARQUIVO_CSV.exists():
            return dados_iniciais()

        desatualizado = (
            not ARQUIVO_JSON.exists()
            or ARQUIVO_CSV.stat().st_mtime_ns > ARQUIVO_JSON.stat().st_mtime_ns
        )

        if desatualizado:
            from analise import carregar_vagas, gerar_dados_dashboard
            gerar_dados_dashboard(carregar_vagas(), salvar=True)

        with ARQUIVO_JSON.open("r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)

        if not isinstance(dados, dict) or not isinstance(dados.get("vagas"), list):
            raise ValueError("Formato inválido em dashboard_dados.json.")

        return dados


def normalizar(valor):
    texto = unicodedata.normalize("NFKD", str(valor or "").casefold())
    return "".join(
        caractere for caractere in texto
        if not unicodedata.combining(caractere)
    ).strip()


def valor_exibicao(valor):
    return str(valor).strip() if valor is not None and str(valor).strip() else "Não informado"


def fontes_vaga(vaga):
    fontes = vaga.get("fontes_origem") or [vaga.get("fonte")]
    if not isinstance(fontes, list):
        fontes = [fontes]
    return [str(fonte).strip() for fonte in fontes if fonte is not None and str(fonte).strip()]


def filtrar_vagas(vagas, filtros):
    texto = normalizar(filtros.get("q", ""))
    estado = normalizar(filtros.get("estado", ""))
    cidade = normalizar(filtros.get("cidade", ""))
    modalidade = normalizar(filtros.get("modalidade", ""))
    fonte = normalizar(filtros.get("fonte", ""))
    resultado = []

    for vaga in vagas:
        campos_texto = " ".join(
            str(vaga.get(campo) or "")
            for campo in ("titulo", "empresa", "cidade", "estado", "descricao")
        )
        if texto and texto not in normalizar(campos_texto):
            continue
        if estado and estado != normalizar(valor_exibicao(vaga.get("estado"))):
            continue
        if cidade and cidade != normalizar(valor_exibicao(vaga.get("cidade"))):
            continue
        if modalidade and modalidade != normalizar(valor_exibicao(vaga.get("modalidade"))):
            continue
        if fonte and not any(fonte == normalizar(item) for item in fontes_vaga(vaga)):
            continue
        resultado.append(vaga)

    return resultado


def ordenar_vagas(vagas, campo, ordem):
    campo = campo if campo in CAMPOS_ORDENACAO else "titulo"
    reverso = ordem == "desc"

    def chave(vaga):
        valor = vaga.get(campo)
        if valor is None or str(valor).strip() == "":
            return None
        if campo == "bolsa_valor":
            try:
                return float(valor)
            except (TypeError, ValueError):
                return None
        return normalizar(valor)

    preenchidas = [vaga for vaga in vagas if chave(vaga) is not None]
    ausentes = [vaga for vaga in vagas if chave(vaga) is None]
    return sorted(preenchidas, key=chave, reverse=reverso) + ausentes


@app.errorhandler(FileNotFoundError)
def arquivo_ausente(erro):
    return jsonify({"erro": str(erro)}), 404


@app.errorhandler(ValueError)
def dados_invalidos(erro):
    return jsonify({"erro": str(erro)}), 422


@app.errorhandler(json.JSONDecodeError)
def json_invalido(erro):
    return jsonify({"erro": "dashboard_dados.json contém JSON inválido."}), 422


@app.route("/")
def inicio():
    return render_template("index.html", dados=carregar_dados())


@app.route("/api/status")
def status():
    dados = carregar_dados()
    return jsonify({
        "status": "ok",
        "area": dados.get("metadados", {}).get("area"),
        "gerado_em": dados.get("metadados", {}).get("gerado_em"),
        "oportunidades": len(dados["vagas"])
    })


@app.route("/api/indicadores")
def indicadores():
    dados = carregar_dados()
    return jsonify({chave: valor for chave, valor in dados.items() if chave != "vagas"})


@app.route("/api/filtros")
def opcoes_filtros():
    vagas = carregar_dados()["vagas"]
    estados = {valor_exibicao(vaga.get("estado")) for vaga in vagas}
    modalidades = {valor_exibicao(vaga.get("modalidade")) for vaga in vagas}
    cidades = {
        (valor_exibicao(vaga.get("cidade")), valor_exibicao(vaga.get("estado")))
        for vaga in vagas
    }
    fontes = {fonte for vaga in vagas for fonte in fontes_vaga(vaga)}
    ordenar = lambda valor: (valor == "Não informado", normalizar(valor))

    return jsonify({
        "estados": sorted(estados, key=ordenar),
        "cidades": [
            {"cidade": cidade, "estado": estado}
            for cidade, estado in sorted(
                cidades, key=lambda item: (ordenar(item[1]), ordenar(item[0]))
            )
        ],
        "modalidades": sorted(modalidades, key=ordenar),
        "fontes": sorted(fontes, key=ordenar)
    })


@app.route("/api/vagas")
def listar_vagas():
    pagina_texto = request.args.get("pagina", "1")
    por_pagina_texto = request.args.get("por_pagina", "10")

    try:
        pagina = int(pagina_texto)
        por_pagina = int(por_pagina_texto)
    except (ValueError, TypeError):
        return jsonify({"erro": "Parâmetros de paginação inválidos."}), 400
    ordenar_por = request.args.get("ordenar_por", default="titulo", type=str)
    ordem = request.args.get("ordem", default="asc", type=str)

    if pagina is None or por_pagina is None or pagina < 1 or not 1 <= por_pagina <= 100:
        return jsonify({"erro": "Use pagina >= 1 e por_pagina entre 1 e 100."}), 400

    if ordem not in {"asc", "desc"}:
        ordem = "asc"
    if ordenar_por not in CAMPOS_ORDENACAO:
        ordenar_por = "titulo"

    dados = carregar_dados()
    vagas = ordenar_vagas(
        filtrar_vagas(dados["vagas"], request.args), ordenar_por, ordem
    )

    total = len(vagas)
    total_paginas = max(1, ceil(total / por_pagina))
    pagina = min(pagina, total_paginas)
    inicio = (pagina - 1) * por_pagina

    return jsonify({
        "area": dados.get("metadados", {}).get("area"),
        "total": total,
        "pagina": pagina,
        "por_pagina": por_pagina,
        "total_paginas": total_paginas,
        "ordenar_por": ordenar_por,
        "ordem": ordem,
        "vagas": vagas[inicio:inicio + por_pagina]
    })


@app.route("/api/dados")
def dados_completos():
    return jsonify(carregar_dados())


def atualizar_estado(**campos):
    with TRAVA_PESQUISA:
        ESTADO_PESQUISA.update(campos)


def receber_aviso_pesquisa(linha):
    if linha.startswith("[FONTE]"):
        fonte = linha.removeprefix("[FONTE]").strip()
        atualizar_estado(
            etapa=f"Coletando vagas — {fonte}",
            fonte=fonte,
            mensagem=f"Consultando anúncios da plataforma {fonte}...",
            progresso_atual=0, progresso_total=0, vagas_salvas=0
        )
        return

    if linha.startswith("[PROGRESSO]"):
        try:
            fonte, atual, total, salvas = (
                linha.removeprefix("[PROGRESSO]").split("|", 3)
            )
            atual, total, salvas = int(atual), int(total), int(salvas)
            if not (0 <= salvas <= atual <= total):
                return
        except (ValueError, TypeError):
            return

        atualizar_estado(
            etapa=f"Coletando vagas — {fonte}",
            fonte=fonte,
            progresso_atual=atual,
            progresso_total=total,
            vagas_salvas=salvas,
            mensagem=f"{atual} de {total} anúncios verificados"
        )
        return

    if linha.startswith("[ETAPA]"):
        etapa = linha.removeprefix("[ETAPA]").strip()
        atualizar_estado(
            etapa=etapa,
            fonte="",
            mensagem=etapa,
            progresso_atual=0, progresso_total=0,
            vagas_salvas=0
        )
        return

    if linha.startswith("Pesquisando:"):
        atualizar_estado(
            mensagem=linha,
            progresso_atual=0,
            progresso_total=0
        )
        return

    for prefixo in ("Total acumulado:", "Vagas únicas acumuladas:"):
        if linha.startswith(prefixo):
            try:
                quantidade = int(linha.split(":", 1)[1].strip())
            except ValueError:
                return
            atualizar_estado(vagas_salvas=quantidade)
            return


def executar_pesquisa_web(area, opcao):
    from pesquisa_web import executar_em_ambiente_isolado

    try:
        resultado = executar_em_ambiente_isolado(
            area, opcao, receber_aviso_pesquisa, TRAVA_DADOS
        )

        falhas = [
            nome for nome, qtd in resultado["fontes"].items()
            if qtd is None
        ]

        mensagem = f"Pesquisa concluída: {resultado['oportunidades']} oportunidades."
        if falhas:
            mensagem += " Fontes com erro: " + ", ".join(falhas) + "."

        atualizar_estado(
            fase="concluido",
            etapa="Pesquisa concluída",
            fonte="",
            progresso_atual=0,
            progresso_total=0,
            oportunidades=resultado["oportunidades"],
            mensagem=mensagem
        )
    except Exception as erro:
        atualizar_estado(
            fase="erro",
            etapa="Erro na pesquisa",
            fonte="",
            progresso_atual=0,
            progresso_total=0,
            mensagem="A pesquisa falhou. Os dados anteriores foram preservados. " + str(erro)[-400:]
        )


@app.route("/api/pesquisa/status", methods=["GET"])
def status_pesquisa():
    with TRAVA_PESQUISA:
        return jsonify(dict(ESTADO_PESQUISA))


@app.route("/api/pesquisa", methods=["POST"])
def iniciar_pesquisa():
    origem = request.headers.get("Origin")

    if origem:
        origem_url = urlsplit(origem)
        destino_url = urlsplit(request.host_url)

        if (origem_url.scheme, origem_url.netloc) != (destino_url.scheme, destino_url.netloc):
            return jsonify({"erro": "Origem da solicitação não permitida."}), 403

    if not request.is_json:
        return jsonify({"erro": "Envie um JSON válido."}), 415

    entrada = request.get_json(silent=True)

    if not isinstance(entrada, dict):
        return jsonify({"erro": "Dados inválidos."}), 400

    area = str(entrada.get("area") or "").strip()
    opcao = str(entrada.get("opcao") or "4").strip()

    if (
        not 2 <= len(area) <= 80
        or any(ord(caractere) < 32 for caractere in area)
        or opcao not in {"1", "2", "3", "4"}
    ):
        return jsonify({"erro": "Informe uma área válida e uma opção de fonte entre 1 e 4."}), 400

    with TRAVA_PESQUISA:
        if ESTADO_PESQUISA["fase"] == "executando":
            return jsonify({"erro": "Já existe uma pesquisa em andamento."}), 409

        ESTADO_PESQUISA.update({
            "fase": "executando",
            "area": area,
            "opcao": opcao,
            "mensagem": "Preparando a coleta...",
            "oportunidades": None,
            "etapa": "Preparando a pesquisa",
            "fonte": "",
            "progresso_atual": 0,
            "progresso_total": 0,
            "vagas_salvas": 0,
            "iniciada_em": datetime.now().isoformat(timespec="seconds")
        })

    Thread(
        target=executar_pesquisa_web,
        args=(area, opcao),
        daemon=True
    ).start()

    return jsonify({"mensagem": "Pesquisa iniciada.", "area": area}), 202


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
