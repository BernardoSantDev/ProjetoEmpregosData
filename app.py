from pathlib import Path
import json
import unicodedata
from math import ceil
from flask import Flask, jsonify, request, render_template

app = Flask(__name__)
app.json.ensure_ascii = False

PASTA_DADOS = Path(__file__).resolve().parent / "dados"
ARQUIVO_CSV = PASTA_DADOS / "vagas_unicas.csv"
ARQUIVO_JSON = PASTA_DADOS / "dashboard_dados.json"
CAMPOS_ORDENACAO = {
    "titulo", "empresa", "cidade", "estado",
    "modalidade", "fonte", "bolsa_valor"
}


def carregar_dados():
    if not ARQUIVO_CSV.exists():
        raise FileNotFoundError(
            "Arquivo vagas_unicas.csv não encontrado. Execute a pesquisa no main.py."
        )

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
    pagina = request.args.get("pagina", default=1, type=int)
    por_pagina = request.args.get("por_pagina", default=10, type=int)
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


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
