import copy
import json
from pathlib import Path
import tempfile
import unittest
from modules.tornozelo import clinical as c
from modules.tornozelo.repository import listar, salvar
from modules.tornozelo.report import gerar_laudo
from scripts.ankle_preview_store import PreviewDB, PreviewConnection

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/tornozelo_lucas_12_sessoes.json'


class AnkleCaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'demo.sqlite3'
        self.fixture = json.loads(FIXTURE.read_text())
        self.db = PreviewDB(self.path)
        self.db.seed(self.fixture['records'])
        self.conn = PreviewConnection(self.db)
        self.pac = self.fixture['paciente']
        self.ep = self.fixture['episodio']

    def test_complete_case_and_expected_outputs(self):
        avals = listar(self.conn, 'avaliacao', self.pac, self.ep)
        sessoes = listar(self.conn, 'sessao', self.pac, self.ep)
        self.assertEqual((len(avals), len(sessoes)), (3, 12))
        for a in avals:
            self.assertEqual(c.validar(a, 'avaliacao', self.pac, self.ep), [])
            self.assertEqual(set(a['Testes_Especiais']), set(c.TESTES_ESPECIAIS))
            self.assertEqual(set(a['Dinamometria']), set(c.MOVIMENTOS))
        for s in sessoes:
            a = c.avaliacao_da_sessao(avals, s)
            self.assertEqual(c.validar(s, 'sessao', self.pac, self.ep, a), [])
            self.assertEqual(set(s['Gestos']), set(c.GESTOS))
        last = sessoes[-1]
        a = c.avaliacao_da_sessao(avals, last)
        self.assertEqual(last['Dor'], 0)
        self.assertEqual(last['Percepcao_Funcao'], 88)
        self.assertEqual(last['GROC'], 5)
        self.assertEqual(c.simetria(a['Dinamometria']['Eversão']['Direito'], a['Dinamometria']['Eversão']['Esquerdo'], 'Direito'), 90)
        self.assertAlmostEqual(c.tolerancia(last['Gestos']), 95.5555555556)
        self.assertIsNone(sessoes[4]['Percepcao_Funcao'])
        self.assertGreater(sessoes[5]['Dor'], sessoes[4]['Dor'])
        self.assertEqual(c.avaliacao_da_sessao(avals, sessoes[0])['Data'], '2026-11-02')
        report = gerar_laudo(self.pac, a, c.historico_ate(sessoes, last['_doc_id']))
        for value in ['88%', '90%', '0/10', '2026-11-28', '35', 'FICTÍCIO']:
            self.assertIn(value, report)

    def test_edits_survive_reopening_and_seeding_without_duplicates(self):
        a = listar(self.conn, 'avaliacao', self.pac, self.ep)[0]
        state = {'paciente':self.pac,'membro_ativo':c.REGIAO,'tornozelo_episodio':self.ep,
                 'tornozelo_id_avaliacao':a['_doc_id'],'tornozelo_id_avaliacao_versoes':{a['_doc_id']:a['_versao']}}
        stale = copy.deepcopy(state)
        salvar(self.db, state, 'avaliacao', {**a,'Notas_Forca':'Edição local de teste'})
        reopened = PreviewDB(self.path)
        reopened.seed(self.fixture['records'])
        rows = listar(PreviewConnection(reopened), 'avaliacao', self.pac, self.ep)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['Notas_Forca'], 'Edição local de teste')
        self.assertEqual(len(listar(PreviewConnection(reopened),'sessao',self.pac,self.ep)), 12)
        with self.assertRaisesRegex(ValueError, 'mudou'):
            salvar(reopened, stale, 'avaliacao', {**a,'Notas_Forca':'Outra edição'})
