import copy
import contextlib
import io
import subprocess
import json
import shutil
import tempfile
import threading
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


def criar_vagas_exemplo(area="Administração"):
    descricao = (
        "Organização de documentos e análise de relatórios internos. "
        "Apoio a processos administrativos, indicadores, planilhas "
        "e atendimento aos setores da organização. "
    )

    base = {
        "tipo_vaga": "vacancy_type_internship",
        "classificacao_estagio": "Estágio identificado",
        "compatibilidade_area": "Exata",
        "motivo_compatibilidade": "Área identificada no título",
        "localizacao": None,
        "modalidade": "Presencial",
        "descricao": descricao,
        "salario_texto": "R$ 1.000,00",
        "bolsa_valor": 1000,
        "bolsa_min": None,
        "bolsa_max": None,
        "data_publicacao": "2026-11-25",
        "prazo_inscricao": "2026-12-20",
        "cursos": area,
        "escolaridade": "Ensino Superior",
        "experiencia": None,
        "termo_busca": f"estágio {area}",
        "area_pesquisada": area,
        "revisao_necessaria": False
    }

    especificacoes = [
        ("Gupy", "101", "gupy_101", "Estágio em Administração", "Empresa Alfa", "Belo Horizonte", "MG", "https://exemplo.org/gupy/101"),
        ("InfoJobs", "202", "infojobs_202", "Estágio em Administração", "Empresa Alfa", "Belo Horizonte", "MG", "https://exemplo.org/infojobs/202"),
        ("Super Estágios", "303", "superestagios_303", "Estágio em RH", "Empresa Beta", "São Paulo", "SP", "https://exemplo.org/super/303"),
        ("Gupy", "404", "gupy_404", "Estágio em Administração", "Empresa Gama", "Belo Horizonte", "MG", "https://exemplo.org/gupy/404"),
        ("Super Estágios", "303", "superestagios_303", "Estágio em RH", "Empresa Beta", "São Paulo", "SP", "https://exemplo.org/super/303")
    ]

    vagas = []
    for fonte, id_fonte, id_unico, titulo, empresa, cidade, estado, url in especificacoes:
        vaga = dict(base)
        vaga.update({
            "fonte": fonte,
            "id_fonte": id_fonte,
            "id_unico": id_unico,
            "titulo": titulo,
            "empresa": empresa,
            "cidade": cidade,
            "estado": estado,
            "url": url
        })
        vagas.append(vaga)

    return pd.DataFrame(vagas)


class TesteProcessamento(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.pasta = Path(self.temporario.name) / "dados"
        self.pasta.mkdir()

        for modulo in (analise, deduplicar):
            alteracao = patch.object(modulo, "PASTA_DADOS", self.pasta)
            alteracao.start()
            self.addCleanup(alteracao.stop)

        self.vagas = criar_vagas_exemplo()
        self.salvar_base()

    def salvar_base(self):
        self.vagas.to_csv(
            self.pasta / "vagas_padronizadas.csv",
            encoding="utf-8-sig",
            index=False
        )

    def gerar(self):
        with contextlib.redirect_stdout(io.StringIO()):
            unicas = deduplicar.gerar_vagas_unicas()
            dados = analise.gerar_dados_dashboard(
                analise.carregar_vagas(), salvar=True
            )
        return unicas, dados

    def test_01_deduplicacao_e_totais(self):
        unicas, dados = self.gerar()
        self.assertEqual(len(self.vagas), 5)
        self.assertEqual(len(unicas), 3)
        self.assertEqual(dados["resumo"]["anuncios"], 5)
        self.assertEqual(dados["resumo"]["oportunidades"], 3)
        self.assertEqual(len(dados["vagas"]), 3)
        self.assertTrue((unicas["qtd_anuncios"] >= 1).all())
        self.assertEqual(int(unicas["qtd_anuncios"].sum()), 5)

    def test_02_preservacao_dos_links(self):
        unicas, dados = self.gerar()
        todas_urls = set(self.vagas["url"].dropna())
        urls_finais = set()

        for _, vaga in unicas.iterrows():
            urls = json.loads(vaga["urls_origem"])
            ids = json.loads(vaga["ids_origem"])
            fontes = json.loads(vaga["fontes_origem"])
            self.assertTrue(urls)
            self.assertTrue(ids)
            self.assertTrue(fontes)
            self.assertIn(vaga["url"], urls)
            urls_finais.update(urls)

        self.assertEqual(todas_urls, urls_finais)
        self.assertTrue(all(vaga["urls_origem"] for vaga in dados["vagas"]))

    def test_03_mantem_empresas_diferentes(self):
        unicas, _ = self.gerar()
        self.assertEqual(set(unicas["empresa"]), {
            "Empresa Alfa", "Empresa Beta", "Empresa Gama"
        })

    def test_04_funciona_para_outra_area(self):
        self.vagas["area_pesquisada"] = "Engenharia"
        self.salvar_base()
        _, dados = self.gerar()
        self.assertEqual(dados["metadados"]["area"], "Engenharia")
        self.assertEqual(dados["resumo"]["oportunidades"], 3)

    def test_05_arquivo_json_consistente(self):
        _, dados = self.gerar()
        arquivo = self.pasta / "dashboard_dados.json"
        self.assertTrue(arquivo.is_file())
        carregado = json.loads(arquivo.read_text(encoding="utf-8"))
        self.assertEqual(carregado["resumo"], dados["resumo"])
        self.assertEqual(len(carregado["vagas"]), len(dados["vagas"]))
        self.assertEqual(
            sum(carregado["resumo"]["por_fonte"].values()),
            4
        )

    def test_06_datas_e_bolsas(self):
        _, dados = self.gerar()
        self.assertEqual(dados["bolsas"]["com_valor"], 3)
        self.assertEqual(dados["bolsas"]["media_referencia"], 1000)
        self.assertEqual(dados["temporal"]["com_publicacao"], 3)


class TestePublicacao(unittest.TestCase):
    def setUp(self):
        self.temporario = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporario.cleanup)
        self.raiz = Path(self.temporario.name)
        self.base = self.raiz / "projeto"
        self.base.mkdir()
        self.dados = self.base / "dados"
        self.dados.mkdir()
        self.trava = threading.RLock()
        alteracao = patch.object(pesquisa_web, "BASE", self.base)
        alteracao.start()
        self.addCleanup(alteracao.stop)

    def test_07_publicacao_substitui_resultados(self):
        (self.dados / "dashboard_dados.json").write_text(
            '{"versao": "antiga"}', encoding="utf-8"
        )
        (self.dados / "vagas_gupy.csv").write_text(
            "antigo", encoding="utf-8"
        )
        temporario = self.raiz / "coleta"
        (temporario / "dados").mkdir(parents=True)
        (temporario / "dados" / "dashboard_dados.json").write_text(
            '{"versao": "nova"}', encoding="utf-8"
        )
        (temporario / "dados" / "vagas_unicas.csv").write_text(
            "novo", encoding="utf-8"
        )

        pesquisa_web.publicar_resultados(temporario, self.trava)
        self.assertEqual(json.loads(
            (self.dados / "dashboard_dados.json").read_text(encoding="utf-8")
        )["versao"], "nova")
        self.assertFalse((self.dados / "vagas_gupy.csv").exists())
        self.assertEqual(
            (self.dados / "vagas_unicas.csv").read_text(encoding="utf-8"),
            "novo"
        )

    def test_08_falha_na_coleta_preserva_dados(self):
        atual = self.dados / "dashboard_dados.json"
        atual.write_text('{"versao": "antiga"}', encoding="utf-8")
        (self.base / "pesquisa_web.py").write_text(
            "print('exemplo')", encoding="utf-8"
        )

        class ProcessoComErro:
            stdout = ["Falha de coleta simulada\n"]

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def wait(self):
                return 1

            def kill(self):
                return None

        with patch.object(pesquisa_web, "ARQUIVOS_PYTHON", ("pesquisa_web.py",)):
            with patch.object(pesquisa_web.subprocess, "Popen", return_value=ProcessoComErro()):
                with patch.object(pesquisa_web.threading, "Timer"):
                    with self.assertRaises(RuntimeError):
                        pesquisa_web.executar_em_ambiente_isolado(
                            "Administração", "4", lambda _: None, self.trava
                        )

        self.assertEqual(
            json.loads(atual.read_text(encoding="utf-8"))["versao"],
            "antiga"
        )


@unittest.skipUnless(FLASK_DISPONIVEL, "Flask não instalado neste ambiente")
class TesteAPIDashboard(unittest.TestCase):
    def setUp(self):
        self.estado_original = copy.deepcopy(backend.ESTADO_PESQUISA)
        self.addCleanup(self.restaurar_estado)
        self.dados = self.criar_resposta()
        alteracao = patch.object(backend, "carregar_dados", return_value=self.dados)
        alteracao.start()
        self.addCleanup(alteracao.stop)
        self.cliente = backend.app.test_client()

    def restaurar_estado(self):
        backend.ESTADO_PESQUISA.clear()
        backend.ESTADO_PESQUISA.update(self.estado_original)

    @staticmethod
    def criar_resposta():
        especificacoes = [
            ("1", "Análise de processos", "Empresa Alfa", "Belo Horizonte", "MG", "Gupy", "Presencial", 1000),
            ("2", "Estágio em gestão", "Empresa Beta", "São Paulo", "SP", "InfoJobs", "Híbrido", 900),
            ("3", "Estágio em RH", "Empresa Gama", "Belo Horizonte", "MG", "Super Estágios", None, 1200),
            ("4", "Estágio administrativo", "Empresa Delta", "Juiz de Fora", "MG", "Gupy", "Remoto", None),
            ("5", "Estágio financeiro", "Empresa Epsilon", "Belo Horizonte", "MG", "Gupy", "Presencial", 1100)
        ]
        vagas = []
        for id_, titulo, empresa, cidade, estado, fonte, modalidade, bolsa in especificacoes:
            vagas.append({
                "id_unico": f"teste_{id_}",
                "titulo": titulo,
                "empresa": empresa,
                "cidade": cidade,
                "estado": estado,
                "fonte": fonte,
                "fontes_origem": [fonte],
                "modalidade": modalidade,
                "bolsa_valor": bolsa,
                "salario_texto": "",
                "descricao": "Dados de teste",
                "url": f"https://exemplo.org/{id_}",
                "urls_origem": [f"https://exemplo.org/{id_}"]
            })

        return {
            "metadados": {
                "area": "Administração",
                "gerado_em": "2026-11-30T12:00:00-03:00"
            },
            "resumo": {
                "oportunidades": 5,
                "anuncios": 5,
                "por_fonte": {"Gupy": 3, "InfoJobs": 1, "Super Estágios": 1}
            },
            "empresas": {"empresas_distintas": 5, "ranking": []},
            "bolsas": {
                "com_valor": 4,
                "a_combinar": 0,
                "nao_informado": 1,
                "media_referencia": 1050,
                "mediana_referencia": 1050,
                "distribuicao": []
            },
            "localidades": {"estados": [], "cidades": []},
            "modalidades": [],
            "competencias": {"ranking": []},
            "formacao": {"ranking_cursos": []},
            "temporal": {},
            "vagas": vagas
        }

    def test_09_pagina_inicial_sem_menu_lateral(self):
        resposta = self.cliente.get("/")
        self.assertEqual(resposta.status_code, 200)
        html = resposta.get_data(as_text=True)
        self.assertIn("Pesquisar novos estágios", html)
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)
        self.assertIn('id="loadingNovaPesquisa"', html)

    def test_10_status_e_indicadores(self):
        status = self.cliente.get("/api/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.get_json()["oportunidades"], 5)
        indicadores = self.cliente.get("/api/indicadores")
        self.assertEqual(indicadores.status_code, 200)
        self.assertNotIn("vagas", indicadores.get_json())
        self.assertEqual(indicadores.get_json()["resumo"]["oportunidades"], 5)

    def test_11_filtros_e_combinacoes(self):
        filtros = self.cliente.get("/api/filtros").get_json()
        self.assertIn("MG", filtros["estados"])
        self.assertIn("Gupy", filtros["fontes"])
        self.assertTrue(any(
            item["cidade"] == "Belo Horizonte" and item["estado"] == "MG"
            for item in filtros["cidades"]
        ))
        resultado = self.cliente.get("/api/vagas?estado=MG&fonte=Gupy").get_json()
        self.assertEqual(resultado["total"], 3)
        self.assertTrue(all(
            vaga["estado"] == "MG" and vaga["fonte"] == "Gupy"
            for vaga in resultado["vagas"]
        ))

    def test_12_busca_ignora_acentos(self):
        resultado = self.cliente.get("/api/vagas?q=analise").get_json()
        self.assertEqual(resultado["total"], 1)
        self.assertEqual(resultado["vagas"][0]["empresa"], "Empresa Alfa")

    def test_13_paginacao_e_ordenacao(self):
        resultado = self.cliente.get(
            "/api/vagas?pagina=2&por_pagina=2&ordenar_por=bolsa_valor&ordem=desc"
        ).get_json()
        self.assertEqual(resultado["total"], 5)
        self.assertEqual(resultado["pagina"], 2)
        self.assertEqual(resultado["total_paginas"], 3)
        self.assertEqual(len(resultado["vagas"]), 2)
        self.assertEqual(
            [vaga["bolsa_valor"] for vaga in resultado["vagas"]],
            [1000, 900]
        )

    def test_14_parametros_invalidos(self):
        self.assertEqual(self.cliente.get("/api/vagas?pagina=0").status_code, 400)
        self.assertEqual(self.cliente.get("/api/vagas?por_pagina=101").status_code, 400)
        self.assertEqual(self.cliente.get("/api/vagas?por_pagina=abc").status_code, 400)

    def test_15_status_de_progresso(self):
        backend.receber_aviso_pesquisa("[FONTE]Super Estágios")
        backend.receber_aviso_pesquisa("[PROGRESSO]Super Estágios|7|60|6")
        resposta = self.cliente.get("/api/pesquisa/status")
        dados = resposta.get_json()
        self.assertEqual(dados["progresso_atual"], 7)
        self.assertEqual(dados["progresso_total"], 60)
        self.assertEqual(dados["vagas_salvas"], 6)

    def test_16_impede_pesquisas_simultaneas(self):
        backend.ESTADO_PESQUISA["fase"] = "executando"
        resposta = self.cliente.post(
            "/api/pesquisa",
            json={"area": "Engenharia", "opcao": "4"}
        )
        self.assertEqual(resposta.status_code, 409)

    def test_17_valida_nova_pesquisa(self):
        self.assertEqual(self.cliente.post(
            "/api/pesquisa", json={"area": "A", "opcao": "4"}
        ).status_code, 400)
        self.assertEqual(self.cliente.post(
            "/api/pesquisa", json={"area": "Engenharia", "opcao": "9"}
        ).status_code, 400)
        self.assertEqual(self.cliente.post(
            "/api/pesquisa",
            data="dados inválidos",
            content_type="text/plain"
        ).status_code, 415)
        self.assertEqual(self.cliente.post(
            "/api/pesquisa",
            json={"area": "Engenharia", "opcao": "4"},
            headers={"Origin": "https://outro-site.example"}
        ).status_code, 403)

    def test_18_inicia_pesquisa_sem_executar_coletores(self):
        with patch.object(backend, "Thread") as thread_simulada:
            resposta = self.cliente.post(
                "/api/pesquisa",
                json={"area": "Engenharia", "opcao": "1"}
            )
            self.assertEqual(resposta.status_code, 202)
            self.assertEqual(backend.ESTADO_PESQUISA["fase"], "executando")
            thread_simulada.return_value.start.assert_called_once()


class TesteInterface(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(__file__).resolve().parents[1]

    def test_19_html_sem_sidebar(self):
        arquivo = self.raiz / "templates" / "index.html"
        self.assertTrue(arquivo.is_file(), "templates/index.html não encontrado")
        html = arquivo.read_text(encoding="utf-8")
        self.assertIn('id="formNovaPesquisa"', html)
        self.assertIn('id="loadingNovaPesquisa"', html)
        self.assertNotIn('class="sidebar"', html)
        self.assertNotIn('class="topbar"', html)

    def test_20_javascript_carregado(self):
        html = (self.raiz / "templates" / "index.html").read_text(encoding="utf-8")
        for nome in ("charts.js", "table.js", "search.js"):
            arquivo = self.raiz / "static" / "js" / nome
            self.assertTrue(arquivo.is_file(), f"Arquivo ausente: {nome}")
            self.assertIn(nome, html)

    @unittest.skipUnless(shutil.which("node"), "Node.js não instalado")
    def test_21_sintaxe_dos_javascripts(self):
        for nome in ("charts.js", "table.js", "search.js"):
            arquivo = self.raiz / "static" / "js" / nome
            resultado = subprocess.run(
                ["node", "--check", str(arquivo)],
                text=True,
                capture_output=True,
                check=False
            )
            self.assertEqual(resultado.returncode, 0, resultado.stderr)


class TesteBaseReal(unittest.TestCase):
    def test_22_integridade_do_csv_existente(self):
        arquivo = Path(__file__).resolve().parents[1] / "dados" / "vagas_unicas.csv"
        if not arquivo.is_file():
            self.skipTest("Nenhum CSV de pesquisa disponível")

        vagas = pd.read_csv(arquivo, dtype={"id_unico": "string"})
        self.assertFalse(vagas["id_unico"].isna().any())
        self.assertFalse(vagas["id_unico"].duplicated().any())
        anuncios = pd.to_numeric(vagas["qtd_anuncios"], errors="coerce")
        self.assertFalse(anuncios.isna().any())
        self.assertTrue((anuncios >= 1).all())
        self.assertGreaterEqual(int(anuncios.sum()), len(vagas))

    def test_23_integridade_do_json_existente(self):
        raiz = Path(__file__).resolve().parents[1] / "dados"
        csv = raiz / "vagas_unicas.csv"
        arquivo = raiz / "dashboard_dados.json"
        if not csv.is_file() or not arquivo.is_file():
            self.skipTest("CSV e JSON ainda não foram gerados")
        if arquivo.stat().st_mtime_ns < csv.stat().st_mtime_ns:
            self.skipTest("JSON antigo será atualizado ao abrir o dashboard")

        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        vagas = pd.read_csv(csv)
        self.assertEqual(len(vagas), len(dados["vagas"]))
        self.assertEqual(dados["resumo"]["oportunidades"], len(vagas))


if __name__ == "__main__":
    unittest.main(verbosity=2)
