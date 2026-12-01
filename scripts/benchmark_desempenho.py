
from pathlib import Path
from statistics import median
from math import ceil
from time import perf_counter
from unittest.mock import patch
from contextlib import redirect_stdout
import tempfile
import shutil
import io

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app
from analise import carregar_vagas, gerar_dados_dashboard
import deduplicar


BASE = Path(__file__).resolve().parents[1]
PASTA_DADOS = BASE / "dados"
REPETICOES = 15


def medir_tempo(nome, funcao, repeticoes=REPETICOES):
    tempos = []

    funcao()

    for _ in range(repeticoes):
        inicio = perf_counter()
        funcao()
        tempo = (perf_counter() - inicio) * 1000
        tempos.append(tempo)

    tempos.sort()

    mediana = median(tempos)
    indice = max(0, ceil(len(tempos) * 0.95) - 1)
    p95 = tempos[indice]

    print(
        f"{nome}: "
        f"mediana={mediana:.2f} ms | "
        f"p95={p95:.2f} ms"
    )

    return {
        "operacao": nome,
        "mediana_ms": round(mediana, 2),
        "p95_ms": round(p95, 2)
    }


def testar_api():
    print("\nDESEMPENHO DA API FLASK")

    rotas = [
        ("/", "Página inicial"),
        ("/api/status", "Status"),
        ("/api/indicadores", "Indicadores"),
        ("/api/filtros", "Opções de filtros"),
        ("/api/vagas", "Tabela de vagas"),
        (
            "/api/vagas?estado=MG",
            "Filtro por estado"
        ),
        (
            "/api/vagas?fonte=Gupy",
            "Filtro por plataforma"
        ),
        ("/api/dados", "JSON completo")
    ]

    with app.test_client() as cliente:
        for rota, nome in rotas:
            def executar():
                resposta = cliente.get(rota)

                if resposta.status_code != 200:
                    raise RuntimeError(
                        f"{nome}: HTTP {resposta.status_code}"
                    )

                return resposta

            medir_tempo(nome, executar)


def testar_analise():
    print("\nDESEMPENHO DA ANÁLISE")

    vagas = carregar_vagas()

    print(f"Oportunidades analisadas: {len(vagas)}")

    medir_tempo(
        "Carregamento do CSV",
        carregar_vagas
    )

    medir_tempo(
        "Geração dos indicadores",
        lambda: gerar_dados_dashboard(
            vagas,
            salvar=False
        ),
        repeticoes=10
    )


def testar_deduplicacao():
    print("\nDESEMPENHO DA DEDUPLICAÇÃO")

    origem = PASTA_DADOS / "vagas_padronizadas.csv"

    if not origem.exists():
        print("CSV padronizado não encontrado.")
        return

    with tempfile.TemporaryDirectory() as pasta:
        temporario = Path(pasta)

        shutil.copy2(
            origem,
            temporario / "vagas_padronizadas.csv"
        )

        def executar():
            with redirect_stdout(io.StringIO()):
                return deduplicar.gerar_vagas_unicas()

        with patch.object(
            deduplicar,
            "PASTA_DADOS",
            temporario
        ):
            medir_tempo(
                "Processamento da deduplicação",
                executar,
                repeticoes=10
            )


def main():
    print("===================================")
    print("   BENCHMARK DE DESEMPENHO")
    print("===================================")

    arquivo = PASTA_DADOS / "vagas_unicas.csv"

    if not arquivo.exists():
        print("Execute uma pesquisa antes do benchmark.")
        return

    testar_api()
    testar_analise()
    testar_deduplicacao()

    print("\nBENCHMARK FINALIZADO")


if __name__ == "__main__":
    main()
