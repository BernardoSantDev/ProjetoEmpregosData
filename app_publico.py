import logging
import os
import secrets
import hashlib
import hmac
from datetime import timedelta
from pathlib import Path
from threading import Lock, Thread
from urllib.parse import urlsplit

from flask import jsonify, request, session
from werkzeug.middleware.proxy_fix import ProxyFix

import app as backend
import public_store as store

SEGREDO = os.getenv("PUBLIC_SECRET_KEY")
if not SEGREDO or len(SEGREDO) < 32:
    raise RuntimeError("Configure PUBLIC_SECRET_KEY com ao menos 32 caracteres.")

app = backend.app
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
app.secret_key = SEGREDO
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("PUBLIC_COOKIE_SECURE", "1") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    MAX_CONTENT_LENGTH=4096
)

store.inicializar()
TRAVA_PUBLICACAO = Lock()
LOG = logging.getLogger("observatorio.publico")


def identificador():
    visitante = session.get("observatorio_visitante")
    try:
        return store.validar_visitante(visitante)
    except ValueError:
        visitante = secrets.token_hex(16)
        session["observatorio_visitante"] = visitante
        session.permanent = True
        return visitante


@app.before_request
def preparar_visitante():
    if request.path != "/health":
        identificador()
        if not session.get("csrf_pesquisa"):
            session["csrf_pesquisa"] = secrets.token_urlsafe(32)


@app.after_request
def cabecalhos_seguranca(resposta):
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["X-Frame-Options"] = "DENY"
    resposta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.path.startswith("/api/"):
        resposta.headers["Cache-Control"] = "private, no-store, max-age=0"
    return resposta


@app.route("/health")
def saude():
    return jsonify({"status": "ok"})


def carregar_dados_publico():
    resultado = store.carregar_resultado(identificador())
    return resultado if resultado is not None else backend.dados_iniciais()


backend.carregar_dados = carregar_dados_publico


def reportar_progresso(visitante, linha):
    if linha.startswith("[FONTE]"):
        fonte = linha.removeprefix("[FONTE]").strip()
        store.atualizar_estado(
            visitante, etapa=f"Coletando vagas — {fonte}", fonte=fonte,
            mensagem=f"Consultando anúncios da plataforma {fonte}...",
            progresso_atual=0, progresso_total=0, vagas_salvas=0
        )
    elif linha.startswith("[PROGRESSO]"):
        try:
            fonte, atual, total, salvas = linha.removeprefix("[PROGRESSO]").split("|", 3)
            atual, total, salvas = int(atual), int(total), int(salvas)
            if not 0 <= salvas <= atual <= total:
                return
        except ValueError:
            return
        store.atualizar_estado(
            visitante, etapa=f"Coletando vagas — {fonte}", fonte=fonte,
            mensagem=f"{atual} de {total} anúncios verificados",
            progresso_atual=atual, progresso_total=total, vagas_salvas=salvas
        )
    elif linha.startswith("[ETAPA]"):
        etapa = linha.removeprefix("[ETAPA]").strip()
        store.atualizar_estado(
            visitante, etapa=etapa, fonte="", mensagem=etapa,
            progresso_atual=0, progresso_total=0, vagas_salvas=0
        )
    elif linha.startswith("Pesquisando:"):
        store.atualizar_estado(visitante, mensagem=linha[:200])


def executar_pesquisa_publica(visitante, area, opcao):
    from pesquisa_web import executar_em_ambiente_isolado

    try:
        destino = store.pasta_visitante(visitante)
        resultado = executar_em_ambiente_isolado(
            area, opcao,
            lambda linha: reportar_progresso(visitante, linha),
            TRAVA_PUBLICACAO,
            destino=destino
        )
        if store.carregar_resultado(visitante) is None:
            raise RuntimeError("O resultado não pôde ser publicado.")
        falhas = [nome for nome, qtd in resultado.get("fontes", {}).items() if qtd is None]
        mensagem = f"Pesquisa concluída: {resultado['oportunidades']} oportunidades."
        if falhas:
            mensagem += " Fontes indisponíveis: " + ", ".join(falhas) + "."
        store.atualizar_estado(
            visitante, fase="concluido", etapa="Pesquisa concluída",
            fonte="", oportunidades=resultado["oportunidades"],
            mensagem=mensagem, progresso_atual=0, progresso_total=0
        )
    except Exception:
        LOG.exception("A coleta pública falhou")
        store.atualizar_estado(
            visitante, fase="erro", etapa="Erro na pesquisa", fonte="",
            progresso_atual=0, progresso_total=0,
            mensagem="Não foi possível concluir a pesquisa. Resultados anteriores desta sessão foram preservados."
        )


def status_pesquisa_publico():
    estado = store.ler_estado(identificador())
    estado.pop("iniciada_timestamp", None)
    estado["csrf_token"] = session["csrf_pesquisa"]
    return jsonify(estado)


def iniciar_pesquisa_publica():
    origem = request.headers.get("Origin")
    if origem:
        try:
            origem_url = urlsplit(origem)
            if origem_url.netloc.lower() != request.host.lower() or origem_url.scheme != request.scheme:
                return jsonify({"erro": "Origem não permitida."}), 403
        except ValueError:
            return jsonify({"erro": "Origem não permitida."}), 403

    if not secrets.compare_digest(
        request.headers.get("X-CSRF-Token", ""), session["csrf_pesquisa"]
    ):
        return jsonify({"erro": "Sessão inválida. Atualize a página e tente novamente."}), 403

    if not request.is_json:
        return jsonify({"erro": "Envie dados em formato JSON."}), 415

    entrada = request.get_json(silent=True)
    if not isinstance(entrada, dict):
        return jsonify({"erro": "Dados inválidos."}), 400

    area = entrada.get("area")
    opcao = entrada.get("opcao", "4")
    if not isinstance(area, str) or not isinstance(opcao, str):
        return jsonify({"erro": "Área ou fonte inválida."}), 400
    area = area.strip()
    if (not 2 <= len(area) <= 80
            or any(ord(c) < 32 or ord(c) == 127 for c in area)
            or opcao not in {"1", "2", "3", "4"}):
        return jsonify({"erro": "Informe uma área válida e escolha as fontes disponíveis."}), 400

    visitante = identificador()
    endereco = request.remote_addr or "desconhecido"
    ip_id = hmac.new(SEGREDO.encode(), endereco.encode(), hashlib.sha256).hexdigest()
    codigo, mensagem = store.reservar_pesquisa(visitante, area, opcao, ip_id=ip_id)
    if codigo != 202:
        return jsonify({"erro": mensagem}), codigo

    try:
        Thread(target=executar_pesquisa_publica, args=(visitante, area, opcao), daemon=True).start()
    except Exception:
        LOG.exception("Falha ao iniciar processo")
        store.atualizar_estado(visitante, fase="erro", mensagem="Falha ao iniciar pesquisa.")
        return jsonify({"erro": "Falha ao iniciar pesquisa."}), 503

    return jsonify({"mensagem": mensagem, "area": area}), 202


app.view_functions["status_pesquisa"] = status_pesquisa_publico
app.view_functions["iniciar_pesquisa"] = iniciar_pesquisa_publica
