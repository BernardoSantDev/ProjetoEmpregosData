
import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import analise
import deduplicar
import pesquisa_web

try:
    import app as backend
    FLASK_DISPONIVEL = True
except ModuleNotFoundError as erro:
    if erro.name != "flask":
        raise
    backend = None
    FLASK_DISPONIVEL = False


def criar_base(area):
    descricao = (
        f"Atuação em projetos e atividades da área de {area}. "
        "Organização de informações, elaboração de relatórios, "
        "análise de indicadores e apoio às equipes em processos internos. "
        "Participação em reuniões e acompanhamento de resultados."
    )

    exemplos = [
        ("Gupy", "101", "Empresa Alfa", "Belo Horizonte", "MG", f"Estágio em {area}"),
        ("InfoJobs", "202", "Empresa Alfa", "Belo Horizonte", "MG", f"Estágio em {area}"),
        ("Super Estágios", "303", "Empresa Beta", "São Paulo", "SP", f"Estágio em {area} - Projetos")
    ]

    vagas = []

    for fonte, codigo, empresa, cidade, estado, titulo in exemplos:
        vagas.append({
            "id_unico": f"{fonte.lower().replace(' ', '')}_{codigo}",
            "id_fonte": codigo,
            "fonte": fonte,
            "titulo": titulo,
            "empresa": empresa,
            "cidade": cidade,
            "estado": estado,
            "descricao": descricao,
            "url": f"https://exemplo.org/{fonte.lower().replace(' ', '')}/{codigo}",
            "area_pesquisada": area,
            "modalidade": "Presencial",
            "salario_texto": "R$ 1.000,00",
            "bolsa_valor": 1000,
            "bolsa_min": None,
            "bolsa_max": None,
            "cursos": area,
            "escolaridade": "Ensino Superior",
            "experiencia": None,
            "data_publicacao": "2026-11-25",
            "prazo_inscricao": "2026-12-20",
            "classificacao_estagio": "Estágio identificado",
            "compatibilidade_area": "Exata",
            "revisao_necessaria": False
        })

    return pd.DataFrame(vagas)


class TesteAreasDados(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.pasta = Path(self.temporario.name) / "dados"
        self.pasta.mkdir()

        for modulo in (analise, deduplicar):
            substituicao = patch.object(
                modulo, "PASTA_DADOS", self.pasta
            )
            substituicao.start()
            self.addCleanup(substituicao.stop)

    def analisar(self, area):
        criar_base(area).to_csv(
            self.pasta / "vagas_padronizadas.csv",
            index=False,
            encoding="utf-8-sig"
        )

        with contextlib.redirect_stdout(io.StringIO()):
            unicas = deduplicar.gerar_vagas_unicas()
            dados = analise.gerar_dados_dashboard(
                analise.carregar_vagas(), salvar=True
            )

        self.assertEqual(len(unicas), 2)
        self.assertEqual(dados["metadados"]["area"], area)
        self.assertEqual(dados["resumo"]["anuncios"], 3)
        self.assertEqual(dados["resumo"]["oportunidades"], 2)
        self.assertEqual(len(dados["vagas"]), 2)
        self.assertEqual(
            sum(dados["resumo"]["por_fonte"].values()), 3
        )
        self.assertEqual(dados["bolsas"]["com_valor"], 2)
        self.assertTrue(
            all(vaga["urls_origem"] for vaga in dados["vagas"])
        )

        return dados

    def test_01_administracao(self):
        self.analisar("Administração")

    def test_02_engenharia(self):
        self.analisar("Engenharia")

    def test_03_psicologia(self):
        self.analisar("Psicologia")

    def test_04_ciencia_de_dados(self):
        self.analisar("Ciência de Dados")

    def test_05_pesquisa_nova_nao_mistura_area_anterior(self):
        anterior = self.analisar("Administração")
        atual = self.analisar("Psicologia")

        self.assertNotEqual(
            anterior["metadados"]["area"],
            atual["metadados"]["area"]
        )

        self.assertTrue(
            all(
                "Psicologia" in vaga["titulo"]
                for vaga in atual["vagas"]
            )
        )

        salvo = json.loads(
            (self.pasta / "dashboard_dados.json")
            .read_text(encoding="utf-8")
        )

        self.assertEqual(
            salvo["metadados"]["area"], "Psicologia"
        )

    def test_06_impede_misturar_areas_em_um_csv(self):
        vagas = criar_base("Administração")
        vagas.loc[0, "area_pesquisada"] = "Engenharia"

        vagas.to_csv(
            self.pasta / "vagas_padronizadas.csv",
            index=False,
            encoding="utf-8-sig"
        )

        with contextlib.redirect_stdout(io.StringIO()):
            deduplicar.gerar_vagas_unicas()

        with self.assertRaisesRegex(
            ValueError, "mais de uma área"
        ):
            analise.carregar_vagas()


class TestePipelineGenerico(unittest.TestCase):
    def executar_cenario(self, area, opcao, resultados, total):
        with patch(
            "main.executar_pesquisa",
            return_value=resultados
        ) as coleta, patch(
            "padronizar.consolidar_pesquisa",
            return_value=pd.DataFrame({"id": range(total)})
        ) as padronizacao, patch(
            "deduplicar.gerar_vagas_unicas",
            return_value=pd.DataFrame({"id": range(total)})
        ) as consolidacao, patch(
            "analise.carregar_vagas",
            return_value=pd.DataFrame({"id": range(total)})
        ), patch(
            "analise.gerar_dados_dashboard",
            return_value={
                "vagas": [{} for _ in range(total)]
            }
        ) as analise_mock:

            saida = io.StringIO()

            with contextlib.redirect_stdout(saida):
                pesquisa_web.executar_pipeline(area, opcao)

            coleta.assert_called_once_with(area, opcao)
            padronizacao.assert_called_once_with(area)
            consolidacao.assert_called_once_with()
            analise_mock.assert_called_once()

            resultado = next(
                linha
                for linha in saida.getvalue().splitlines()
                if linha.startswith("[RESULTADO]")
            )

            self.assertEqual(
                json.loads(
                    resultado.removeprefix("[RESULTADO]")
                )["area"],
                area
            )

    def test_07_administracao_somente_gupy(self):
        self.executar_cenario(
            "Administração", "1", {"Gupy": 4}, 4
        )

    def test_08_psicologia_somente_infojobs(self):
        self.executar_cenario(
            "Psicologia", "2", {"InfoJobs": 3}, 3
        )

    def test_09_engenharia_com_fonte_indisponivel(self):
        self.executar_cenario(
            "Engenharia",
            "4",
            {
                "Gupy": 3,
                "InfoJobs": None,
                "Super Estágios": 2
            },
            5
        )

    def test_10_ciencia_de_dados_super_estagios(self):
        self.executar_cenario(
            "Ciência de Dados",
            "3",
            {"Super Estágios": 2},
            2
        )

    def test_11_area_sem_resultados_nao_publica(self):
        with patch(
            "main.executar_pesquisa",
            return_value={
                "Gupy": 0,
                "InfoJobs": 0,
                "Super Estágios": 0
            }
        ), patch(
            "padronizar.consolidar_pesquisa"
        ) as padronizar_mock:

            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(
                    RuntimeError, "Nenhuma plataforma"
                ):
                    pesquisa_web.executar_pipeline(
                        "Curso Inexistente", "4"
                    )

            padronizar_mock.assert_not_called()


@unittest.skipUnless(
    FLASK_DISPONIVEL,
    "Flask não disponível neste ambiente"
)
class TesteAreasAPI(unittest.TestCase):
    def setUp(self):
        original = copy.deepcopy(backend.ESTADO_PESQUISA)

        def restaurar():
            backend.ESTADO_PESQUISA.clear()
            backend.ESTADO_PESQUISA.update(original)

        self.addCleanup(restaurar)

        backend.ESTADO_PESQUISA["fase"] = "ocioso"
        self.cliente = backend.app.test_client()

    def test_12_aceita_areas_e_fontes_diferentes(self):
        casos = [
            ("Administração", "1"),
            ("Engenharia", "4"),
            ("Psicologia", "2"),
            ("Ciência de Dados", "3")
        ]

        with patch.object(backend, "Thread") as processo:
            for area, opcao in casos:
                with self.subTest(area=area):
                    backend.ESTADO_PESQUISA["fase"] = "ocioso"

                    resposta = self.cliente.post(
                        "/api/pesquisa",
                        json={
                            "area": area,
                            "opcao": opcao
                        }
                    )

                    self.assertEqual(
                        resposta.status_code, 202
                    )
                    self.assertEqual(
                        backend.ESTADO_PESQUISA["area"],
                        area
                    )
                    self.assertEqual(
                        backend.ESTADO_PESQUISA["opcao"],
                        opcao
                    )

            self.assertEqual(
                processo.return_value.start.call_count,
                len(casos)
            )

    def test_13_indicadores_refletem_area_escolhida(self):
        dados = backend.dados_iniciais()

        dados["metadados"]["area"] = "Psicologia"
        dados["resumo"]["area"] = "Psicologia"

        with patch.object(
            backend, "carregar_dados", return_value=dados
        ):
            resposta = self.cliente.get("/api/status")

            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(
                resposta.get_json()["area"],
                "Psicologia"
            )

    def test_14_filtros_nao_dependem_da_area(self):
        dados = backend.dados_iniciais()
        dados["metadados"]["area"] = "Engenharia"

        dados["vagas"] = [
            {
                "titulo": "Estágio em Engenharia",
                "empresa": "Empresa A",
                "cidade": "Juiz de Fora",
                "estado": "MG",
                "modalidade": "Presencial",
                "fonte": "Gupy",
                "fontes_origem": ["Gupy"]
            },
            {
                "titulo": "Estágio em Engenharia",
                "empresa": "Empresa B",
                "cidade": "São Paulo",
                "estado": "SP",
                "modalidade": "Híbrido",
                "fonte": "InfoJobs",
                "fontes_origem": ["InfoJobs"]
            }
        ]

        with patch.object(
            backend, "carregar_dados", return_value=dados
        ):
            resultado = self.cliente.get(
                "/api/vagas?estado=MG&fonte=Gupy"
            ).get_json()

            self.assertEqual(resultado["total"], 1)
            self.assertEqual(
                resultado["vagas"][0]["cidade"],
                "Juiz de Fora"
            )


if __name__ == "__main__":
    unittest.main()
