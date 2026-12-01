import copy
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import app as backend
    FLASK_DISPONIVEL = True
except ModuleNotFoundError as erro:
    if erro.name != "flask":
        raise
    backend = None
    FLASK_DISPONIVEL = False


BASE = Path(__file__).resolve().parents[1]


def arquivo_projeto(caminho):
    candidato = BASE / caminho
    if candidato.is_file():
        return candidato.read_text(encoding="utf-8")
    raise AssertionError(f"Arquivo não encontrado: {candidato}")


class TesteSegurancaEstatica(unittest.TestCase):
    def test_01_servidor_restrito_ao_computador_local(self):
        codigo = arquivo_projeto("app.py")
        self.assertIn('host="127.0.0.1"', codigo)

    def test_02_modo_debug_desativado(self):
        codigo = arquivo_projeto("app.py")
        self.assertIn("debug=False", codigo)

    def test_03_textos_das_vagas_sao_escapados(self):
        codigo = arquivo_projeto("static/js/table.js")
        self.assertIn("function escaparHTML(", codigo)
        self.assertIn("escaparHTML(vaga.titulo", codigo)
        self.assertIn("escaparHTML(vaga.empresa", codigo)

    def test_04_links_aceitam_apenas_http_e_https(self):
        codigo = arquivo_projeto("static/js/table.js")
        self.assertIn("function urlSegura(", codigo)
        self.assertIn('["http:", "https:"]', codigo)
        self.assertIn("urls.map(urlSegura).filter(Boolean)", codigo)
        self.assertIn('rel="noopener noreferrer"', codigo)


@unittest.skipUnless(FLASK_DISPONIVEL, "Flask não instalado neste ambiente")
class TesteSegurancaAPI(unittest.TestCase):
    def setUp(self):
        with backend.TRAVA_PESQUISA:
            estado_original = copy.deepcopy(backend.ESTADO_PESQUISA)
            backend.ESTADO_PESQUISA["fase"] = "ocioso"

        def restaurar_estado():
            with backend.TRAVA_PESQUISA:
                backend.ESTADO_PESQUISA.clear()
                backend.ESTADO_PESQUISA.update(estado_original)

        self.addCleanup(restaurar_estado)
        simulacao_thread = patch.object(backend, "Thread")
        self.thread = simulacao_thread.start()
        self.addCleanup(simulacao_thread.stop)
        self.cliente = backend.app.test_client()

    def enviar(self, dados, **opcoes):
        return self.cliente.post("/api/pesquisa", json=dados, **opcoes)

    def test_05_rejeita_origin_externo(self):
        resposta = self.enviar(
            {"area": "Engenharia", "opcao": "1"},
            headers={"Origin": "https://site-externo.invalid"}
        )
        self.assertEqual(resposta.status_code, 403)
        self.thread.assert_not_called()

    def test_06_aceita_origin_local(self):
        resposta = self.enviar(
            {"area": "Engenharia", "opcao": "1"},
            headers={"Origin": "http://localhost"},
            base_url="http://localhost"
        )
        self.assertEqual(resposta.status_code, 202)
        self.thread.return_value.start.assert_called_once()

    def test_07_nao_aceita_get_para_iniciar_pesquisa(self):
        resposta = self.cliente.get("/api/pesquisa")
        self.assertEqual(resposta.status_code, 405)
        self.thread.assert_not_called()

    def test_08_rejeita_formulario_em_vez_de_json(self):
        resposta = self.cliente.post(
            "/api/pesquisa",
            data={"area": "Engenharia", "opcao": "1"}
        )
        self.assertEqual(resposta.status_code, 415)
        self.thread.assert_not_called()

    def test_09_rejeita_json_malformado(self):
        resposta = self.cliente.post(
            "/api/pesquisa",
            data="{",
            content_type="application/json"
        )
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_10_rejeita_json_que_nao_seja_objeto(self):
        resposta = self.enviar(["Engenharia", "1"])
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_11_rejeita_area_muito_curta(self):
        resposta = self.enviar({"area": "A", "opcao": "1"})
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_12_rejeita_area_com_mais_de_80_caracteres(self):
        resposta = self.enviar({"area": "A" * 81, "opcao": "1"})
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_13_rejeita_caracteres_de_controle(self):
        resposta = self.enviar({
            "area": "Engenharia\nFinanceira",
            "opcao": "1"
        })
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_14_rejeita_fonte_invalida(self):
        resposta = self.enviar({"area": "Engenharia", "opcao": "5"})
        self.assertEqual(resposta.status_code, 400)
        self.thread.assert_not_called()

    def test_15_bloqueia_pesquisas_simultaneas(self):
        with backend.TRAVA_PESQUISA:
            backend.ESTADO_PESQUISA["fase"] = "executando"
        resposta = self.enviar({"area": "Engenharia", "opcao": "1"})
        self.assertEqual(resposta.status_code, 409)
        self.thread.assert_not_called()

    def test_16_escapa_html_de_empresa_na_pagina(self):
        dados = backend.dados_iniciais()
        dados["empresas"]["ranking"] = [{
            "empresa": "<script>alert('x')</script>",
            "quantidade": 1
        }]
        with patch.object(backend, "carregar_dados", return_value=dados):
            resposta = self.cliente.get("/")
        self.assertEqual(resposta.status_code, 200)
        pagina = resposta.get_data(as_text=True)
        self.assertNotIn("<script>alert('x')</script>", pagina)
        self.assertIn("&lt;script&gt;", pagina)

    def test_17_rejeita_paginacao_invalida(self):
        resposta = self.cliente.get("/api/vagas?pagina=abc&por_pagina=10")
        self.assertEqual(resposta.status_code, 400)


if __name__ == "__main__":
    unittest.main()
