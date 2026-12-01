import json
from contextlib import contextmanager
import os
import re
import sqlite3
import time
from pathlib import Path

ROOT = Path(os.environ.get("OBSERVATORIO_STORAGE_DIR", "/tmp/observatorio-publico"))
DB = ROOT / "pesquisas.sqlite3"
RESULTS = ROOT / "resultados"
SESSION_RE = re.compile(r"[a-f0-9]{32}\Z")
MAX_SECONDS = 22 * 60
RETENTION_SECONDS = 7 * 24 * 3600


def inicializar():
    ROOT.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    with conectar() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS pesquisas (
            visitante TEXT PRIMARY KEY,
            estado TEXT NOT NULL,
            atualizado REAL NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS limites (
            identificador TEXT NOT NULL,
            momento REAL NOT NULL
        )""")
        db.execute("CREATE INDEX IF NOT EXISTS idx_limites ON limites (identificador, momento)")


@contextmanager
def conectar():
    db = sqlite3.connect(DB, timeout=15)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def validar_visitante(visitante):
    if not isinstance(visitante, str) or not SESSION_RE.fullmatch(visitante):
        raise ValueError("Identificador de sessão inválido.")
    return visitante


def pasta_visitante(visitante):
    return RESULTS / validar_visitante(visitante)


def estado_inicial():
    return {
        "fase": "ocioso", "area": "", "opcao": "4",
        "mensagem": "Nenhuma pesquisa iniciada nesta sessão.",
        "oportunidades": None, "iniciada_em": None,
        "etapa": "", "fonte": "", "progresso_atual": 0,
        "progresso_total": 0, "vagas_salvas": 0,
        "iniciada_timestamp": 0
    }


def ler_estado(visitante):
    validar_visitante(visitante)
    with conectar() as db:
        linha = db.execute(
            "SELECT estado FROM pesquisas WHERE visitante = ?", (visitante,)
        ).fetchone()
        if linha is None:
            return estado_inicial()
        estado = json.loads(linha["estado"])
        if estado.get("fase") == "executando" and time.time() - estado.get("iniciada_timestamp", 0) > MAX_SECONDS:
            estado["fase"] = "erro"
            estado["mensagem"] = "A pesquisa foi interrompida. Tente novamente mais tarde."
            db.execute(
                "UPDATE pesquisas SET estado=?, atualizado=? WHERE visitante=?",
                (json.dumps(estado, ensure_ascii=False), time.time(), visitante)
            )
        return estado


def atualizar_estado(visitante, **campos):
    validar_visitante(visitante)
    with conectar() as db:
        db.execute("BEGIN IMMEDIATE")
        linha = db.execute(
            "SELECT estado FROM pesquisas WHERE visitante=?", (visitante,)
        ).fetchone()
        if linha is None:
            return
        estado = json.loads(linha["estado"])
        estado.update(campos)
        db.execute(
            "UPDATE pesquisas SET estado=?, atualizado=? WHERE visitante=?",
            (json.dumps(estado, ensure_ascii=False), time.time(), visitante)
        )


def reservar_pesquisa(visitante, area, opcao, ip_id=None):
    validar_visitante(visitante)
    limpar_antigos()
    agora = time.time()
    max_global = max(1, int(os.environ.get("PUBLIC_MAX_JOBS_HOUR", "6")))
    max_visitante = max(1, int(os.environ.get("PUBLIC_MAX_SESSION_HOUR", "2")))
    max_ip = max(1, int(os.environ.get("PUBLIC_MAX_IP_HOUR", "3")))
    cooldown = max(60, int(os.environ.get("PUBLIC_COOLDOWN_SECONDS", "600")))
    with conectar() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM limites WHERE momento < ?", (agora - 3600,))
        linhas = db.execute("SELECT visitante, estado FROM pesquisas").fetchall()
        for linha in linhas:
            estado = json.loads(linha["estado"])
            if estado.get("fase") == "executando":
                if agora - estado.get("iniciada_timestamp", 0) <= MAX_SECONDS:
                    mensagem = ("Você já possui uma pesquisa em andamento." if linha["visitante"] == visitante
                                else "O sistema já está atendendo outra pesquisa. Tente novamente em alguns minutos.")
                    return 409, mensagem
                estado["fase"] = "erro"
                estado["mensagem"] = "O processamento foi interrompido."
                db.execute("UPDATE pesquisas SET estado=?, atualizado=? WHERE visitante=?",
                           (json.dumps(estado, ensure_ascii=False), agora, linha["visitante"]))

        anteriores = db.execute(
            "SELECT momento FROM limites WHERE identificador=? ORDER BY momento DESC",
            ("sessao:" + visitante,)
        ).fetchall()
        if anteriores and agora - anteriores[0]["momento"] < cooldown:
            restante = int(cooldown - (agora - anteriores[0]["momento"])) + 1
            return 429, f"Aguarde aproximadamente {restante // 60 + 1} minuto(s) para pesquisar novamente."
        if len(anteriores) >= max_visitante:
            return 429, "Limite de pesquisas desta sessão atingido. Tente novamente em uma hora."
        if ip_id:
            total_ip = db.execute("SELECT COUNT(*) AS n FROM limites WHERE identificador=?", ("ip:" + ip_id,)).fetchone()["n"]
            if total_ip >= max_ip:
                return 429, "Limite de pesquisas por conexão atingido. Tente novamente mais tarde."
        total = db.execute("SELECT COUNT(*) AS n FROM limites WHERE identificador='global'").fetchone()["n"]
        if total >= max_global:
            return 429, "Limite de pesquisas do serviço atingido. Tente novamente mais tarde."

        estado = estado_inicial()
        estado.update({
            "fase": "executando", "area": area, "opcao": opcao,
            "mensagem": "Preparando a coleta...", "etapa": "Preparando a pesquisa",
            "iniciada_timestamp": agora,
            "iniciada_em": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(agora))
        })
        db.execute("""INSERT INTO pesquisas (visitante, estado, atualizado) VALUES (?, ?, ?)
            ON CONFLICT(visitante) DO UPDATE SET estado=excluded.estado, atualizado=excluded.atualizado""",
            (visitante, json.dumps(estado, ensure_ascii=False), agora))
        identificadores = [("global", agora), ("sessao:" + visitante, agora)]
        if ip_id:
            identificadores.append(("ip:" + ip_id, agora))
        db.executemany("INSERT INTO limites (identificador, momento) VALUES (?, ?)", identificadores)
        return 202, "Pesquisa iniciada."


def carregar_resultado(visitante):
    arquivo = pasta_visitante(visitante) / "dashboard_dados.json"
    if not arquivo.is_file():
        return None
    try:
        with arquivo.open("r", encoding="utf-8") as f:
            dados = json.load(f)
    except (ValueError, OSError):
        return None
    if not isinstance(dados, dict) or not isinstance(dados.get("vagas"), list):
        return None
    return dados


def limpar_antigos():
    agora = time.time()
    expirados = []
    with conectar() as db:
        db.execute("BEGIN IMMEDIATE")
        for linha in db.execute("SELECT visitante, estado, atualizado FROM pesquisas").fetchall():
            if agora - linha["atualizado"] > RETENTION_SECONDS and json.loads(linha["estado"]).get("fase") != "executando":
                expirados.append(linha["visitante"])
        for visitante in expirados:
            db.execute("DELETE FROM pesquisas WHERE visitante=?", (visitante,))
        db.execute("DELETE FROM limites WHERE momento < ?", (agora - 3600,))
    for visitante in expirados:
        pasta = pasta_visitante(visitante)
        if pasta.exists():
            import shutil
            shutil.rmtree(pasta)
