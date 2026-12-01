import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import public_store as store


class TesteArmazenamentoPublico(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        patches = [
            patch.object(store, 'ROOT', base),
            patch.object(store, 'DB', base / 'pesquisas.sqlite3'),
            patch.object(store, 'RESULTS', base / 'resultados'),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        store.inicializar()
        self.a = 'a' * 32
        self.b = 'b' * 32

    def test_01_visitantes_isolados(self):
        diretorio = store.pasta_visitante(self.a)
        diretorio.mkdir()
        (diretorio / 'dashboard_dados.json').write_text(json.dumps({'vagas': [{'titulo':'Administração'}]}))
        self.assertIsNone(store.carregar_resultado(self.b))
        self.assertEqual(store.carregar_resultado(self.a)['vagas'][0]['titulo'], 'Administração')

    def test_02_primeira_pesquisa_aceita(self):
        codigo, _ = store.reservar_pesquisa(self.a, 'Engenharia', '4', ip_id='ip1')
        self.assertEqual(codigo, 202)
        self.assertEqual(store.ler_estado(self.a)['fase'], 'executando')

    def test_03_so_uma_pesquisa_ao_mesmo_tempo(self):
        store.reservar_pesquisa(self.a, 'Engenharia', '4')
        codigo, _ = store.reservar_pesquisa(self.b, 'Psicologia', '1')
        self.assertEqual(codigo, 409)

    def test_04_limite_por_sessao(self):
        store.reservar_pesquisa(self.a, 'Engenharia', '4')
        store.atualizar_estado(self.a, fase='concluido')
        codigo, _ = store.reservar_pesquisa(self.a, 'Psicologia', '4')
        self.assertEqual(codigo, 429)

    def test_05_limite_por_ip(self):
        with patch.dict('os.environ', {'PUBLIC_MAX_IP_HOUR':'1','PUBLIC_COOLDOWN_SECONDS':'60'}):
            store.reservar_pesquisa(self.a, 'Engenharia', '1', ip_id='ip1')
            store.atualizar_estado(self.a, fase='concluido')
            codigo, _ = store.reservar_pesquisa(self.b, 'Medicina', '1', ip_id='ip1')
            self.assertEqual(codigo, 429)

    def test_06_estado_somente_proprietario(self):
        store.reservar_pesquisa(self.a, 'Administração', '1')
        self.assertEqual(store.ler_estado(self.b)['fase'], 'ocioso')
        self.assertEqual(store.ler_estado(self.a)['area'], 'Administração')

    def test_07_identificador_invalido(self):
        with self.assertRaises(ValueError):
            store.pasta_visitante('../foo')

    def test_08_json_corrompido(self):
        diretorio = store.pasta_visitante(self.a)
        diretorio.mkdir()
        (diretorio / 'dashboard_dados.json').write_text('{invalido')
        self.assertIsNone(store.carregar_resultado(self.a))

    def test_09_progresso_atualiza_estado(self):
        store.reservar_pesquisa(self.a, 'TI', '4')
        store.atualizar_estado(self.a, progresso_atual=9, progresso_total=60)
        self.assertEqual(store.ler_estado(self.a)['progresso_atual'], 9)
        self.assertEqual(store.ler_estado(self.a)['progresso_total'], 60)

    def test_10_sem_arquivo_da_resultado_vazio(self):
        self.assertIsNone(store.carregar_resultado(self.a))


if __name__ == '__main__':
    unittest.main()
