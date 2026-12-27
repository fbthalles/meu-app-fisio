"""Confronta a ficha, o painel real e o HTML exportado com resultados conhecidos."""
import json
import re
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path
from types import ModuleType
from unittest.mock import patch

from modules.tornozelo import clinical as c
from modules.tornozelo.report import gerar_laudo
from modules.tornozelo.repository import listar
from scripts.ankle_preview_store import PreviewDB, PreviewConnection

ROOT = Path(__file__).resolve().parents[1]


def secao(html, titulo):
    return html.split('<h2>' + titulo + '</h2>', 1)[1].split('</section>', 1)[0]


def linhas(html):
    return [[unescape(re.sub('<[^>]+>', '', col)) for col in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row)]
            for row in re.findall(r'<tr>(.*?)</tr>', html)]


class LucasReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.f = json.loads((ROOT / 'fixtures/tornozelo_lucas_12_sessoes.json').read_text())
        self.db = PreviewDB(Path(self.temp.name) / 'lucas.sqlite3')
        self.db.seed(self.f['records'])
        self.conn = PreviewConnection(self.db)
        self.avs = listar(self.conn, 'avaliacao', self.f['paciente'], self.f['episodio'])
        self.ss = listar(self.conn, 'sessao', self.f['paciente'], self.f['episodio'])
        self.expected = [
            {'idx':0, 'data':'2026-11-03', 'av':'2026-11-02', 'dor':5., 'funcao':43., 'groc':0, 'tolerancia':55., 'texto':'55%',
             'adm':[5.,32.], 'lunge':3., 'edema':55., 'forca':[16.,28.,12.,12.], 'lsi':[64.,70.,60.,60.], 'faam':55., 'resistencia':6.},
            {'idx':11, 'data':'2026-11-28', 'av':'2026-11-24', 'dor':0., 'funcao':88., 'groc':5, 'tolerancia':(10-4/9)*10, 'texto':'95.6%',
             'adm':[18.,48.], 'lunge':10., 'edema':52.2, 'forca':[23.,38.,18.5,18.], 'lsi':[92.,95.,92.5,90.], 'faam':93., 'resistencia':23.},
        ]

    def assert_report(self, html, ex):
        atual = secao(html, 'Objetivo e medidas atuais')
        self.assertIn(f'<strong>{ex["dor"]:g}/10</strong>', atual)
        self.assertIn(f'<strong>{ex["funcao"]:g}%</strong>', atual)
        self.assertIn(f'<strong>{ex["groc"]:g}</strong>', atual)
        adm = secao(html, 'Amplitude de movimento — medida nesta data')
        for d in ex['adm']:
            self.assertIn(f'<strong>D: {d:g}°</strong>', adm)
        ref = secao(html, 'Dinamometria')
        self.assertIn('Fonte: avaliação de ' + ex['av'], ref)
        expected_rows = [[m,f'{d:g} kgf',f'{e:g} kgf',f'{lsi:g}%'] for m,d,e,lsi in zip(c.MOVIMENTOS,ex['forca'],[25.,40.,20.,20.],ex['lsi'])]
        self.assertEqual(linhas(ref)[1:], expected_rows)
        self.assertIn('<b>' + ex['texto'] + '</b>', secao(html, 'Relacional funcional'))
        self.assertIn('sessão de ' + ex['data'], html)
        self.assertIn('Avaliação de referência — ' + ex['av'], html)
        self.assertNotIn('95.5556%', html)
        if ex['idx'] == 0:
            self.assertNotIn('2026-11-24', html)
            self.assertNotIn('2026-11-28', html)
        else:
            # Legitimate different-date measurements are kept, not overwritten to match.
            self.assertIn(['Flexão plantar','47.0','50.0',''], linhas(secao(html, 'Avaliação de referência — 2026-11-24')))
            self.assertIn(['Flexão plantar','48.0','50.0',''], linhas(secao(html, 'Registro da sessão selecionada')))

    def test_record_sources_manual_calculations_and_report(self):
        for ex in self.expected:
            with self.subTest(data=ex['data']):
                s = self.ss[ex['idx']]
                a = c.avaliacao_da_sessao(self.avs,s)
                self.assertEqual((s['Data'],a['Data']),(ex['data'],ex['av']))
                self.assertEqual(s['Dor'],ex['dor'])
                self.assertEqual(s['Percepcao_Funcao'],ex['funcao'])
                self.assertEqual(s['GROC'],ex['groc'])
                self.assertEqual([s['ADM'][m]['Direito'] for m in c.MOVIMENTOS[:2]],ex['adm'])
                self.assertEqual(s['Lunge']['Joelho à parede']['Direito'],ex['lunge'])
                self.assertEqual(s['Edema']['Figura de oito']['Direito'],ex['edema'])
                self.assertEqual(a['Questionarios']['FAAM — atividades diárias (%)']['Valor'],ex['faam'])
                self.assertEqual(a['Resistencia']['Elevação unipodal do calcanhar']['Direito'],ex['resistencia'])
                self.assertAlmostEqual(c.tolerancia(s['Gestos']),ex['tolerancia'])
                html = gerar_laudo(self.f['paciente'],a,c.historico_ate(self.ss,s['_doc_id']))
                self.assert_report(html,ex)
        self.assertEqual(c.percentual_formatado(0),'0%')
        self.assertEqual(c.percentual_formatado(None),'Não medido')

    def test_real_panel_and_download_use_same_first_and_last_records(self):
        import streamlit as st
        from streamlit.testing.v1 import AppTest
        fake = ModuleType('firebase_client')
        fake.db,fake.conn,fake.invalidar_cache = self.db,self.conn,lambda *args:None
        outputs=[]
        def download(label,data,*args,**kwargs):
            outputs.append(data)
            return False
        sys.modules.pop('modules.tornozelo.ui',None)
        self.addCleanup(lambda:sys.modules.pop('modules.tornozelo.ui',None))
        script = '''
import streamlit as st, importlib
from services.patient_context import preparar_contexto_paciente
st.session_state.setdefault('paciente', PACIENTE)
st.session_state.setdefault('membro_ativo', 'Tornozelo e pé')
st.session_state.setdefault('modulo_ativo', 'painel')
preparar_contexto_paciente(st.session_state)
ui=importlib.import_module('modules.tornozelo.ui')
getattr(ui, 'render_' + st.session_state.modulo_ativo)()
'''.replace('PACIENTE',repr(self.f['paciente']))
        with patch.dict(sys.modules,{'firebase_client':fake}),patch.object(st,'download_button',side_effect=download):
            app=AppTest.from_string(script).run(timeout=30)
            for ex in self.expected:
                app.selectbox(key='tornozelo_sessao_painel').select(self.ss[ex['idx']]['_doc_id']).run()
                self.assertEqual([e.message for e in app.exception],[])
                self.assertEqual([e.value for e in app.error],[])
                self.assertEqual([m.value for m in app.metric],[
                    f'{ex["dor"]:g}/10', '7/10' if ex['idx']==0 else '1/10',
                    f'{ex["adm"][0]:g}°', ex['texto'], f'{ex["lsi"][1]:g}%', f'{ex["funcao"]:g}%'])
                dfs=[d.value for d in app.dataframe]
                evolution=next(d for d in dfs if 'GROC (−7 a +7)' in d.columns)
                self.assertEqual(len(evolution),ex['idx']+1)
                self.assertEqual(evolution.iloc[-1]['GROC (−7 a +7)'],ex['groc'])
                self.assertAlmostEqual(evolution.iloc[-1]['Tolerância (%)'],ex['tolerancia'])
                force=next(d for d in dfs if 'LSI (%)' in d.columns)
                self.assertEqual(force['Direito'].tolist(),ex['forca'])
                self.assertEqual(force['LSI (%)'].tolist(),ex['lsi'])
                next(b for b in app.button if b.label == 'Gerar laudo').click().run()
                self.assertFalse(app.exception)
                self.assert_report(outputs[-1],ex)
            # Verify the actual assessment editor, not only the persisted dictionaries.
            app.session_state['modulo_ativo']='avaliacao'
            app.run()
            for ex in self.expected:
                av=c.avaliacao_da_sessao(self.avs,self.ss[ex['idx']])
                app.selectbox(key='tornozelo_escolha_avaliacao').select(av['_doc_id']).run()
                self.assertEqual([e.message for e in app.exception],[])
                for label,expected in [('Eversão — Direito (kgf)',ex['forca'][-1]),('Flexão plantar — Direito (°)',av['ADM']['Flexão plantar']['Direito']),('Função percebida do tornozelo/pé (% do normal)',av['Percepcao_Funcao'])]:
                    self.assertEqual(next(w for w in app.number_input if w.label==label).value,expected)
