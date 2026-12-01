from pathlib import Path
from collections import deque
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid

BASE = Path(__file__).resolve().parent
ARQUIVOS_PYTHON = (
    "main.py",
    "coletor.py",
    "coletor_infojobs.py",
    "coletor_superestagios.py",
    "padronizar.py",
    "deduplicar.py",
    "analise.py",
    "pesquisa_web.py"
)
ARQUIVOS_DADOS = (
    "vagas_gupy.csv",
    "vagas_infojobs_atual.csv",
    "vagas_infojobs_filtradas.csv",
    "vagas_superestagios.csv",
    "links_superestagios.csv",
    "vagas_padronizadas.csv",
    "vagas_unicas.csv",
    "dashboard_dados.json"
)


def executar_pipeline(area, opcao):
    from main import executar_pesquisa
    from padronizar import consolidar_pesquisa
    from deduplicar import gerar_vagas_unicas
    from analise import carregar_vagas, gerar_dados_dashboard

    print("[ETAPA] Coletando anúncios nas plataformas", flush=True)
    resultados = executar_pesquisa(area, opcao)

    if not any(isinstance(qtd, int) and qtd > 0 for qtd in resultados.values()):
        raise RuntimeError("Nenhuma plataforma retornou vagas válidas.")

    print("[ETAPA] Padronizando os anúncios", flush=True)
    padronizadas = consolidar_pesquisa(area)

    if padronizadas is None or padronizadas.empty:
        raise RuntimeError("A padronização não produziu vagas.")

    print("[ETAPA] Consolidando oportunidades repetidas", flush=True)
    unicas = gerar_vagas_unicas()

    if unicas is None or unicas.empty:
        raise RuntimeError("A deduplicação não produziu oportunidades.")

    print("[ETAPA] Calculando indicadores do dashboard", flush=True)
    dados = gerar_dados_dashboard(carregar_vagas(), salvar=True)

    if len(dados.get("vagas", [])) != len(unicas):
        raise RuntimeError("O total de vagas no JSON não corresponde ao CSV.")

    print("[RESULTADO]" + json.dumps({
        "oportunidades": len(unicas),
        "fontes": resultados,
        "area": area
    }, ensure_ascii=False), flush=True)


def publicar_resultados(temporario, trava, destino=None):
    origem = temporario / "dados"
    obrigatorios = ("vagas_unicas.csv", "dashboard_dados.json")

    ausentes = [nome for nome in obrigatorios if not (origem / nome).is_file()]
    if ausentes:
        raise FileNotFoundError(
            "Resultado incompleto: " + ", ".join(ausentes)
        )

    destino = Path(destino) if destino is not None else BASE / "dados"
    destino.mkdir(parents=True, exist_ok=True)
    preparados = []

    try:
        for nome in ARQUIVOS_DADOS:
            arquivo = origem / nome

            if arquivo.is_file():
                novo = destino / ("." + nome + ".novo-" + uuid.uuid4().hex)
                shutil.copy2(arquivo, novo)
                preparados.append((novo, destino / nome))

        with trava:
            nomes_novos = {dest.name for _, dest in preparados}

            for novo, atual in preparados:
                os.replace(novo, atual)

            for nome in ARQUIVOS_DADOS:
                if nome not in nomes_novos:
                    atual = destino / nome
                    if atual.is_file():
                        atual.unlink()
    finally:
        for novo, _ in preparados:
            if novo.exists():
                novo.unlink()


def executar_em_ambiente_isolado(area, opcao, aviso, trava, destino=None):
    with tempfile.TemporaryDirectory(prefix="observatorio_") as pasta:
        temporario = Path(pasta)
        (temporario / "dados").mkdir()

        for nome in ARQUIVOS_PYTHON:
            origem = BASE / nome

            if not origem.is_file():
                raise FileNotFoundError(f"Arquivo necessário não encontrado: {nome}")

            shutil.copy2(origem, temporario / nome)

        comando = [
            sys.executable, "-u", str(temporario / "pesquisa_web.py"),
            "--executar", area, opcao
        ]

        ambiente = os.environ.copy()
        ambiente["PYTHONIOENCODING"] = "utf-8"
        ambiente["OBSERVATORIO_WEB"] = "1"
        ultimas_linhas = deque(maxlen=8)
        resumo = {}

        with subprocess.Popen(
            comando,
            cwd=temporario,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=ambiente
        ) as processo:
            limite = threading.Timer(20 * 60, processo.kill)
            limite.daemon = True
            limite.start()

            try:
                for linha in processo.stdout:
                    linha = linha.strip()

                    if not linha:
                        continue

                    ultimas_linhas.append(linha)

                    if linha.startswith("[RESULTADO]"):
                        resumo = json.loads(linha[len("[RESULTADO]"):])
                    else:
                        aviso(linha[:200])

                retorno = processo.wait()
            finally:
                limite.cancel()

        if retorno != 0:
            detalhe = " | ".join(ultimas_linhas)[-500:]
            raise RuntimeError(detalhe or "O processo de coleta falhou.")

        if not resumo or not (temporario / "dados/dashboard_dados.json").is_file():
            raise RuntimeError("A pesquisa terminou sem gerar o dashboard.")

        aviso("[ETAPA] Publicando os novos resultados")
        publicar_resultados(temporario, trava, destino=destino)
        return resumo


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "--executar":
    executar_pipeline(sys.argv[2], sys.argv[3])
