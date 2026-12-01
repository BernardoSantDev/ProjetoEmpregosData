import copy
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import analise
import pesquisa_web

try:
    import app as backend
    FLASK_DISPONIVEL = True
except ModuleNotFoundError as erro:
    if erro.name != "flask":
        raise
    backend = None
    FLASK_DISPONIVEL = False


class TestePesquisasSemResultados(unittest.TestCase):
    def test_01_nenhuma_fonte_retorna_vagas(self):
        from main import executar_pesquisa
        with patch("main.executar_pesquisa", return_value={"Gupy": 0, "InfoJobs": 0}):
            with self.assertRaisesRegex(RuntimeError, "Nenhuma plataforma"):
                pesquisa_web.executar_pipeline("Curso inexistente", "4")

    def test_02_todas_as_fontes_falham(self):
        with patch("main.executar_pesquisa", return_value={"Gupy": None, "InfoJobs": None}):
            with self.assertRaisesRegex(RuntimeError, "Nenhuma plataforma"):
                pesquisa_web.executar_pipeline("Engenharia", "4")


class TestePublicacaoSegura(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.raiz = Path(self.temporario.name)
        self.projeto = self.raiz / "projeto"
        self.dados_anteriores = self.projeto / "dados"
        self.dados_anteriores.mkdir(parents=True)
        self.json_anterior = self.dados_anteriores / "dashboard_dados.json"
        self.csv_anterior = self.dados_anteriores / "vagas_unicas.csv"
        self.json_anterior.write_text('{"versao": "anterior"}', encoding="utf-8")
        self.csv_anterior.write_text("id_unico\nantigo\n", encoding="utf-8")
        self.coleta = self.raiz / "coleta"
        (self.coleta / "dados").mkdir(parents=True)
        self.trava = threading.RLock()
        alteracao = patch.object(pesquisa_web, "BASE", self.projeto)
        alteracao.start()
        self.addCleanup(alteracao.stop)

    def conferir_dados_anteriores(self):
        self.assertEqual(
            json.loads(self.json_anterior.read_text(encoding="utf-8"))["versao"],
            "anterior"
        )
        self.assertEqual(self.csv_anterior.read_text(encoding="utf-8"), "id_unico\nantigo\n")

    def test_03_sem_csv_novo_preserva_resultados(self):
        (self.coleta / "dados" / "dashboard_dados.json").write_text(
            '{"versao": "nova"}', encoding="utf-8"
        )
        with self.assertRaises(FileNotFoundError):
            pesquisa_web.publicar_resultados(self.coleta, self.trava)
        self.conferir_dados_anteriores()

    def test_04_sem_json_novo_preserva_resultados(self):
        (self.coleta / "dados" / "vagas_unicas.csv").write_text(
            "id_unico\nnovo\n", encoding="utf-8"
        )
        with self.assertRaises(FileNotFoundError):
            pesquisa_web.publicar_resultados(self.coleta, self.trava)
        self.conferir_dados_anteriores()

    def test_05_publicacao_completa_atualiza_resultados(self):
        (self.coleta / "dados" / "dashboard_dados.json").write_text(
            '{"versao": "nova"}', encoding="utf-8"
        )
        (self.coleta / "dados" / "vagas_unicas.csv").write_text(
            "id_unico\nnovo\n", encoding="utf-8"
        )
        pesquisa_web.publicar_resultados(self.coleta, self.trava)
        self.assertEqual(
            json.loads(self.json_anterior.read_text(encoding="utf-8"))["versao"],
            "nova"
        )
        self.assertIn("novo", self.csv_anterior.read_text(encoding="utf-8"))


class TesteDadosIncompletos(unittest.TestCase):
    def test_06_bolsas_ausentes_nao_viram_zero(self):
        df = pd.DataFrame({
            "bolsa_valor": [None, None],
            "bolsa_min": [None, None],
            "bolsa_max": [None, None],
            "salario_texto": ["A combinar", None]
        })
        dados = analise.calcular_bolsas(df)
        self.assertEqual(dados["com_valor"], 0)
        self.assertEqual(dados["a_combinar"], 1)
        self.assertEqual(dados["nao_informado"], 1)
        self.assertIsNone(dados["media_referencia"])

    def test_07_localidade_ausente_permanece_na_contagem(self):
        df = pd.DataFrame({
            "cidade": [None, "Juiz de Fora"],
            "estado": [None, "MG"]
        })
        dados = analise.calcular_localidades(df)
        self.assertEqual(sum(item["quantidade"] for item in dados["estados"]), 2)
        self.assertTrue(any(item["estado"] == "Não informado" for item in dados["estados"]))

    def test_08_descricao_ausente_nao_gera_competencia(self):
        df = pd.DataFrame({"descricao": [None, "", "   "]})
        dados = analise.calcular_competencias(df)
        self.assertEqual(dados["vagas_com_mencoes"], 0)
        self.assertEqual(dados["ranking"], [])


@unittest.skipUnless(FLASK_DISPONIVEL, "Flask não disponível neste ambiente")
class TestePrimeiroAcesso(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.raiz = Path(self.temporario.name)
        alteracoes = (
            patch.object(backend, "ARQUIVO_CSV", self.raiz / "vagas_unicas.csv"),
            patch.object(backend, "ARQUIVO_JSON", self.raiz / "dashboard_dados.json")
        )
        for alteracao in alteracoes:
            alteracao.start()
            self.addCleanup(alteracao.stop)
        self.cliente = backend.app.test_client()

    def test_09_pagina_inicial_sem_csv(self):
        resposta = self.cliente.get("/")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Pesquisar novos estágios", resposta.get_data(as_text=True))

    def test_10_status_sem_csv(self):
        resposta = self.cliente.get("/api/status")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json()["oportunidades"], 0)

    def test_11_tabela_sem_csv(self):
        resposta = self.cliente.get("/api/vagas")
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.get_json()
        self.assertEqual(dados["total"], 0)
        self.assertEqual(dados["vagas"], [])

    def test_12_filtros_sem_csv(self):
        resposta = self.cliente.get("/api/filtros")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.get_json()["estados"], [])
        self.assertEqual(resposta.get_json()["fontes"], [])

    def test_13_json_corrompido_retorna_erro_controlado(self):
        self.raiz.joinpath("vagas_unicas.csv").write_text(
            "id_unico\nteste\n", encoding="utf-8"
        )
        json_arquivo = self.raiz / "dashboard_dados.json"
        json_arquivo.write_text("{invalido", encoding="utf-8")
        os.utime(self.raiz / "vagas_unicas.csv", (100, 100))
        os.utime(json_arquivo, (200, 200))
        resposta = self.cliente.get("/api/status")
        self.assertEqual(resposta.status_code, 422)


@unittest.skipUnless(FLASK_DISPONIVEL, "Flask não disponível neste ambiente")
class TesteFalhaEmPesquisa(unittest.TestCase):
    def test_14_erro_de_coleta_atualiza_estado(self):
        anterior = copy.deepcopy(backend.ESTADO_PESQUISA)
        self.addCleanup(backend.ESTADO_PESQUISA.update, anterior)
        with patch("pesquisa_web.executar_em_ambiente_isolado", side_effect=RuntimeError("Falha simulada de rede")):
            backend.executar_pesquisa_web("Engenharia", "4")
        self.assertEqual(backend.ESTADO_PESQUISA["fase"], "erro")
        self.assertIn("Falha simulada", backend.ESTADO_PESQUISA["mensagem"])


if __name__ == "__main__":
    unittest.main()
