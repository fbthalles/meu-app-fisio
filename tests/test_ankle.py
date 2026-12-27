import copy
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from audit_support import MemoryDB, State
from ankle_support import exemplo, banco_exemplo, AnkleMemoryConnection
from modules.tornozelo import clinical as c
from modules.tornozelo.repository import listar, salvar
from modules.tornozelo.report import gerar_laudo, grafico
from services.regions import destino, trocar_regiao


class AnkleClinicalTests(unittest.TestCase):
    def test_zero_missing_unilateral_and_bilateral_force(self):
        self.assertEqual(c.simetria(12, 16, 'Direito'), 75)
        self.assertEqual(c.simetria(0, 16, 'Direito'), 0)
        self.assertEqual(c.simetria(16, 12, 'Esquerdo'), 75)
        self.assertEqual(c.simetria(20, 15, 'Direito', True), 75)
        for d, e, lado in [(None, 16, 'Direito'), (12, 0, 'Direito'), (12, 16, 'Bilateral')]:
            self.assertIsNone(c.simetria(d, e, lado))
        for n in [None, 'texto', float('nan'), float('inf'), True]:
            self.assertIsNone(c.numero(n))

    def test_tolerancia_retains_knee_rule_without_global_recovery_claim(self):
        av, ss = exemplo()
        gestos = {'a': {'Estado': 'Realizado', 'Dor': 0}, 'b': {'Estado': 'Realizado', 'Dor': 2},
                  'c': {'Estado': 'Não testado', 'Dor': 10}, 'd': {'Estado': 'Não liberado'}}
        self.assertEqual(c.tolerancia(gestos), 90)
        gestos['e'] = {'Estado': 'Incapaz de realizar'}
        self.assertEqual(c.tolerancia(gestos), 60)
        self.assertIsNone(c.tolerancia({'a': {'Estado': 'Realizado', 'Dor': None}}))
        resumo = ' '.join(c.resumo_clinico(av, ss))
        self.assertIn('dor de 3/10 para 0/10', resumo)
        self.assertNotIn('significativa', resumo)
        self.assertNotIn('alta', resumo)

    def test_chart_gaps_keep_zero_and_split_independent_series(self):
        pontos = c.pontos_curva([{'Sessão': '1', 'D': 3, 'E': 4}, {'Sessão': '2', 'D': None, 'E': 3}, {'Sessão': '3', 'D': 0, 'E': 2}], ['D', 'E'])
        d = [p for p in pontos if p['Medida'] == 'D']
        self.assertEqual([p['Valor'] for p in d], [3, 0])
        self.assertNotEqual(d[0]['Trecho'], d[1]['Trecho'])
        self.assertEqual(len({p['Trecho'] for p in pontos if p['Medida'] == 'E'}), 1)

    def test_load_restrictions_and_clinical_reference(self):
        av, ss = exemplo()
        self.assertEqual(c.validar(av, 'avaliacao', av['Paciente'], av['Episodio_ID']), [])
        self.assertEqual(c.validar(ss[0], 'sessao', av['Paciente'], av['Episodio_ID'], av), [])
        ss[0]['Restricoes']['Carga'] = 'Sem carga'
        self.assertTrue(c.validar(ss[0], 'sessao', av['Paciente'], av['Episodio_ID'], av))
        self.assertFalse(c.gesto_permitido('Correr', av['Restricoes']))
        self.assertFalse(c.gesto_permitido('Caminhar', {'Carga': 'Carga total'}))
        self.assertTrue(c.validar(ss[1], 'sessao', av['Paciente'], av['Episodio_ID'], {**av, 'Data': '2026-12-20'}))
        self.assertTrue(c.validar({**av, 'Dor': 11}, 'avaliacao', av['Paciente'], av['Episodio_ID']))

    def test_history_respects_identity_date_and_original_assessment(self):
        av, ss = exemplo()
        future = {**av, '_doc_id': 'future', 'Data': '2026-12-15'}
        same_day = {**av, '_doc_id': 'z', 'Dor': 9}
        self.assertEqual(c.avaliacao_da_sessao([av, same_day, future], ss[0]), av)
        self.assertEqual(c.historico_ate(ss, 'sessao-a'), [ss[0]])
        self.assertEqual(c.historico_ate(ss, 'unknown'), [])
        self.assertEqual(c.avaliacao_na_data([future], ss[0]['Data']), {})

    def test_report_preserves_fields_zero_unilateral_and_escapes_text(self):
        av, ss = exemplo()
        html = gerar_laudo('<script>Paciente</script>', av, ss, '<img onerror="x">')
        for txt in ['75%', '0/10', '18 kgf', 'Não medido', 'Hipotrofia'.lower(), 'FAAM-Brasil', 'Maléolo lateral', 'Gaveta anterior', 'Com corrimão']:
            self.assertIn(txt.lower(), html.lower())
        self.assertNotIn('<script>', html)
        self.assertNotIn('<img onerror', html)
        self.assertIn('&lt;img', html)
        self.assertNotIn('135°', html)
        # A missing measurement creates a break instead of a line joining it.
        chart = grafico([{'Data': 'a', 'Dor': 1}, {'Data': 'b'}, {'Data': 'c', 'Dor': 0}], 'Dor', 'Dor', 0, 10)
        self.assertEqual(chart.count('<polyline'), 2)
        self.assertIn('Sem medidas', grafico([{'Data': 'a'}], 'Dor', 'Dor', 0, 10))


class AnkleRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.av, self.ss = exemplo()
        self.state = State(paciente=self.av['Paciente'], membro_ativo=c.REGIAO, tornozelo_episodio=self.av['Episodio_ID'])
        self.db = MemoryDB()

    def test_save_edit_retry_and_concurrency(self):
        ident = salvar(self.db, self.state, 'avaliacao', self.av)
        stale = copy.deepcopy(dict(self.state))
        salvar(self.db, self.state, 'avaliacao', {**self.av, 'Dor': 2})
        self.assertEqual(len(self.db.records), 1)
        self.assertEqual(self.db.records[c.COLECOES['avaliacao'], ident]['Dor'], 2)
        with self.assertRaisesRegex(ValueError, 'mudou'):
            salvar(self.db, stale, 'avaliacao', {**self.av, 'Dor': 3})
        new_state = {**self.state, 'tornozelo_id_avaliacao': None, 'tornozelo_id_avaliacao_versoes': {}}
        self.db.timeout_after_add = True
        with self.assertRaises(TimeoutError):
            salvar(self.db, new_state, 'avaliacao', self.av)
        saved = new_state['tornozelo_id_avaliacao']
        salvar(self.db, new_state, 'avaliacao', self.av)
        self.assertEqual(new_state['tornozelo_id_avaliacao'], saved)
        self.assertEqual(len(self.db.records), 2)

    def test_patient_episode_region_and_archived_isolation(self):
        for i, extra in enumerate([{}, {'Paciente': 'Outro'}, {'Membro': 'Joelho'}, {'Episodio_ID': 'outro'}, {'Arquivado': True}]):
            self.db.collection(c.COLECOES['avaliacao']).document(str(i)).set({**self.av, **extra})
        self.db.collection('Avaliacao_Inicial').document('legado').set({'Paciente': self.av['Paciente'], 'Dor': 9})
        conn = AnkleMemoryConnection(self.db)
        self.assertEqual([r['_doc_id'] for r in listar(conn, 'avaliacao', self.av['Paciente'], self.av['Episodio_ID'])], ['0'])
        self.assertEqual(len(listar(conn, 'avaliacao', self.av['Paciente'], self.av['Episodio_ID'], True)), 2)
        for state in [{**self.state, 'paciente': 'Outro'}, {**self.state, 'membro_ativo': 'Joelho'}, {**self.state, 'tornozelo_episodio': 'outro'}, {**self.state, '_paciente_contexto': 'Outro'}]:
            with self.assertRaises(ValueError):
                salvar(self.db, state, 'avaliacao', self.av)
        self.assertEqual(self.db.records['Avaliacao_Inicial', 'legado']['Dor'], 9)
        # An ID left over from another treatment must never overwrite its record.
        self.state['tornozelo_id_avaliacao'] = '3'
        with self.assertRaisesRegex(ValueError, 'outro contexto'):
            salvar(self.db, self.state, 'avaliacao', self.av)

    def test_route_switch_clears_drafts_and_restores_ankle_url(self):
        import routing
        state = State(paciente='Fictício', membro_ativo='Joelho', doc_id_checkin='joelho', dor=9)
        trocar_regiao(state, c.REGIAO)
        self.assertNotIn('dor', state)
        self.assertNotIn('doc_id_checkin', state)
        self.assertEqual(destino(c.REGIAO, 'Check-in Diário 📝'), ('modules.tornozelo.ui', 'render_sessao'))
        query = {'auth': routing.codificar_sessao_url('teste@example.invalid'), 'pac': 'Fictício', 'reg': c.REGIAO, 'ep': 'tratamento-a', 'mod': 'Painel Analítico 📊'}
        ui = SimpleNamespace(query_params=query, session_state=State())
        with patch.object(routing, 'st', ui):
            routing.aplicar_roteamento()
        self.assertEqual(ui.session_state.membro_ativo, c.REGIAO)
        self.assertEqual(query['ep'], 'tratamento-a')


class AnkleUITests(unittest.TestCase):
    def setUp(self):
        self.db = banco_exemplo()
        fake = ModuleType('firebase_client')
        fake.db, fake.conn, fake.invalidar_cache = self.db, AnkleMemoryConnection(self.db), lambda *a: None
        self.fake_patch = patch.dict(sys.modules, {'firebase_client': fake})
        self.fake_patch.start()
        sys.modules.pop('modules.tornozelo.ui', None)
        self.addCleanup(self.fake_patch.stop)
        self.addCleanup(lambda: sys.modules.pop('modules.tornozelo.ui', None))

    def app(self, pagina='avaliacao'):
        from streamlit.testing.v1 import AppTest
        script = '''
import streamlit as st
from modules.tornozelo import clinical as c
import importlib
ui = importlib.import_module('modules.tornozelo.ui')
st.session_state.setdefault('paciente', 'Paciente fictício tornozelo')
st.session_state.setdefault('membro_ativo', c.REGIAO)
st.session_state.setdefault('modulo_ativo', 'PAGINA')
getattr(ui, 'render_' + st.session_state.modulo_ativo)()
'''.replace('PAGINA', pagina)
        return AppTest.from_string(script).run(timeout=30)

    def widget(self, app, kind, label):
        return next(w for w in getattr(app, kind) if w.label == label)

    def assert_clean(self, app):
        self.assertEqual([e.message for e in app.exception], [])
        self.assertEqual([e.value for e in app.error], [])

    def test_assessment_edit_create_and_archival(self):
        app = self.app()
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'number_input', 'Dor atual (0–10)').value, 4.)
        self.widget(app, 'number_input', 'Dor atual (0–10)').set_value(0).run()
        self.widget(app, 'button', 'Salvar avaliação').click().run()
        self.assert_clean(app)
        self.assertEqual(self.db.records[c.COLECOES['avaliacao'], 'avaliacao-a']['Dor'], 0)
        self.widget(app, 'selectbox', 'Avaliação').select('novo').run()
        self.assert_clean(app)
        self.assertIsNone(self.widget(app, 'number_input', 'Dor atual (0–10)').value)
        self.assertEqual(self.widget(app, 'text_input', 'Queixa principal *').value, '')
        self.widget(app, 'text_input', 'Queixa principal *').input('Reavaliação fictícia').run()
        self.widget(app, 'button', 'Salvar avaliação').click().run()
        self.assert_clean(app)
        rows = listar(AnkleMemoryConnection(self.db), 'avaliacao', 'Paciente fictício tornozelo', 'tratamento-a')
        self.assertEqual(len(rows), 2)
        self.widget(app, 'checkbox', 'Confirmar arquivamento deste registro').check().run()
        self.widget(app, 'button', 'Arquivar').click().run()
        self.assert_clean(app)
        self.assertEqual(len(listar(AnkleMemoryConnection(self.db), 'avaliacao', 'Paciente fictício tornozelo', 'tratamento-a')), 1)
        next(b for b in app.button if b.label.startswith('Restaurar ')).click().run()
        self.assert_clean(app)
        self.assertEqual(len(listar(AnkleMemoryConnection(self.db), 'avaliacao', 'Paciente fictício tornozelo', 'tratamento-a')), 2)

    def test_sessions_old_reference_zero_and_panel(self):
        app = self.app('sessao')
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').value, '—')
        self.assertIsNone(app.session_state['tornozelo_payload']['Dor'])
        self.widget(app, 'selectbox', 'Sessão').select('sessao-b').run()
        self.assertEqual(self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').value, 0.)
        self.widget(app, 'selectbox', 'Sessão').select('sessao-a').run()
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').value, 3.)
        self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').set_value(2).run()
        self.widget(app, 'button', 'Salvar sessão').click().run()
        self.assert_clean(app)
        self.assertEqual(self.db.records[c.COLECOES['sessao'], 'sessao-a']['Dor'], 2)
        self.assertEqual(self.db.records[c.COLECOES['sessao'], 'sessao-b']['Dor'], 0)
        self.widget(app, 'selectbox', 'Sessão').select('novo').run()
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').value, '—')
        self.assertIsNone(app.session_state['tornozelo_payload']['Dor'])
        self.widget(app, 'select_slider', '🔥 Dor atual (0–10)').set_value(1).run()
        self.widget(app, 'button', 'Salvar sessão').click().run()
        self.assert_clean(app)
        self.assertEqual(len(listar(AnkleMemoryConnection(self.db), 'sessao', 'Paciente fictício tornozelo', 'tratamento-a')), 3)
        app.session_state['modulo_ativo'] = 'painel'
        app.run()
        self.assert_clean(app)
        self.widget(app, 'selectbox', 'Sessão em análise').select('sessao-a').run()
        self.assert_clean(app)
        self.assertEqual(app.metric[0].value, '2/10')
        self.widget(app, 'button', 'Gerar laudo').click().run()
        self.assert_clean(app)

    def test_new_treatment_and_patient_switch(self):
        from streamlit.testing.v1 import AppTest
        paciente = 'Paciente fictício tornozelo'
        self.db.collection('Cadastro').document('paciente').set({'Nome': paciente})
        app = AppTest.from_file('streamlit_app.py', default_timeout=30)
        app.secrets['GENUA_EMULADOR'] = False
        app.session_state['user_email'] = 'teste@example.invalid'
        app.run()
        self.widget(app, 'button', paciente).click().run()
        self.widget(app, 'toggle', 'Iniciar novo tratamento').set_value(True).run()
        self.widget(app, 'text_input', 'Queixa principal').input('Fratura fictícia do tornozelo esquerdo').run()
        self.widget(app, 'selectbox', 'Condição principal').select('Fratura / pós-imobilização').run()
        self.widget(app, 'button', 'Confirmar e abrir avaliação de tornozelo e pé').click().run()
        self.assert_clean(app)
        self.assertIsNone(self.widget(app, 'number_input', 'Dor atual (0–10)').value)
        self.assertEqual(self.widget(app, 'text_input', 'Queixa principal *').value, 'Fratura fictícia do tornozelo esquerdo')
        self.assertEqual(self.widget(app, 'selectbox', 'Carga autorizada').value, 'Não informada')
        self.assertEqual(len(listar(AnkleMemoryConnection(self.db), 'episodio', 'Paciente fictício tornozelo')), 2)
        app.session_state['paciente'] = 'Outro fictício'
        app.run()
        self.assert_clean(app)
        self.assertEqual(len(app.number_input), 0)
        self.assertNotIn('tratamento-a', [o for w in app.selectbox for o in w.options])

    def test_new_session_date_reloads_restrictions_from_older_assessment(self):
        from datetime import date
        av, _ = exemplo()
        older = {**av, 'Restricoes': {'Carga': 'Sem carga', 'Testes_Carga': False, 'Impacto': False}, 'Lunge': {}, 'Resistencia': {}, 'Equilibrio': {}, 'Gestos': {}}
        self.db.collection(c.COLECOES['avaliacao']).document('avaliacao-a').set(older)
        self.db.collection(c.COLECOES['avaliacao']).document('avaliacao-nova').set({**av, 'Data': '2026-12-05'})
        app = self.app('sessao')
        self.widget(app, 'selectbox', 'Sessão').select('novo').run()
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'selectbox', 'Carga autorizada').value, 'Carga total')
        self.widget(app, 'date_input', 'Data da sessão').set_value(date(2026, 12, 2)).run()
        self.assert_clean(app)
        self.assertEqual(self.widget(app, 'selectbox', 'Carga autorizada').value, 'Sem carga')
        self.assertFalse(self.widget(app, 'checkbox', 'Testes funcionais em carga autorizados pelo responsável').value)
        self.widget(app, 'button', 'Salvar sessão').click().run()
        self.assert_clean(app)
        rows = listar(AnkleMemoryConnection(self.db), 'sessao', av['Paciente'], av['Episodio_ID'])
        saved = next(r for r in rows if r['_doc_id'] not in ('sessao-a', 'sessao-b'))
        self.assertEqual(saved['Avaliacao_ID'], 'avaliacao-a')
        self.assertEqual(saved['Restricoes']['Carga'], 'Sem carga')

    def test_main_navigation_and_reload_keep_region(self):
        from streamlit.testing.v1 import AppTest
        knee = ModuleType('modulo_avaliacao')
        def render_knee():
            import streamlit as st
            st.info('Joelho preservado — rota de teste')
        knee.render = render_knee
        import streamlit as st
        # AppTest 1.50 cannot serialize single-choice segmented_control. Exercise
        # the entrypoint's existing radio fallback; browser QA covers real widgets.
        with patch.dict(sys.modules, {'modulo_avaliacao': knee}), patch.object(st, 'segmented_control', create=True) as segmented:
            del st.segmented_control
            app = AppTest.from_file('streamlit_app.py')
            app.secrets['GENUA_EMULADOR'] = False
            app.session_state['user_email'] = 'teste@example.invalid'
            paciente = 'Paciente fictício tornozelo'
            self.db.collection('Cadastro').document('paciente').set({'Nome': paciente})
            app.session_state['pagina'] = 'dados_paciente'
            app.run(timeout=30)
            self.assert_clean(app)
            self.widget(app, 'selectbox', 'Buscar paciente').select(paciente).run()
            self.widget(app, 'button', '📝 Ir para o check-in').click().run()
            self.assert_clean(app)
            self.assertEqual(app.session_state['membro_ativo'], c.REGIAO)
            self.assertEqual(app.session_state['modulo_ativo'], 'Check-in Diário 📝')
            self.assertEqual(app.selectbox(key='tornozelo_escolha_sessao').value, 'novo')
            app.run()
            self.assert_clean(app)
            self.assertEqual(app.query_params['reg'], [c.REGIAO])
            query = dict(app.query_params)
            self.widget(app, 'button', 'Pacientes').click().run()
            self.assertNotIn('ep', app.query_params)
            self.widget(app, 'toggle', 'Iniciar novo tratamento').set_value(True).run()
            self.widget(app, 'text_input', 'Queixa principal').input('Dor no joelho esquerdo').run()
            self.widget(app, 'button', 'Confirmar e abrir avaliação de joelho').click().run()
            self.assertEqual(app.session_state['membro_ativo'], 'Joelho')
            self.assert_clean(app)
            self.assertEqual(len(app.number_input), 0)
            self.assertNotIn('ep', app.query_params)
            reloaded = AppTest.from_file('streamlit_app.py')
            reloaded.secrets['GENUA_EMULADOR'] = False
            reloaded.query_params.update(query)
            reloaded.run(timeout=30)
            self.assert_clean(reloaded)
            self.assertEqual(reloaded.session_state['membro_ativo'], c.REGIAO)
            self.assertEqual(reloaded.session_state['tornozelo_episodio'], 'tratamento-a')

    def test_escalas_checkin_preservam_ausencia_e_zero(self):
        app = self.app('sessao')
        self.assert_clean(app)
        for k in ['Dor', 'Dor_24h', 'GROC', 'Meta_Pct', 'Percepcao_Funcao', 'Confianca']:
            self.assertIsNone(app.session_state['tornozelo_payload'][k])
        for controle in app.select_slider:
            if not controle.disabled:
                controle.set_value(0)
        app.run()
        self.assert_clean(app)
        for k in ['Dor', 'Dor_24h', 'GROC', 'Meta_Pct', 'Percepcao_Funcao', 'Confianca']:
            self.assertEqual(app.session_state['tornozelo_payload'][k], 0)
        self.assertNotIn('Dor', app.session_state['tornozelo_payload']['Gestos']['Correr'])
        self.widget(app, 'selectbox', '🏃 Descer escadas').select('Realizado').run()
        self.widget(app, 'select_slider', '🔥 Dor · Descer escadas').set_value(0).run()
        self.assertEqual(app.session_state['tornozelo_payload']['Gestos']['Descer escadas']['Dor'], 0)
        self.widget(app, 'selectbox', '🏃 Descer escadas').select('Incapaz de realizar').run()
        self.assertNotIn('Dor', app.session_state['tornozelo_payload']['Gestos']['Descer escadas'])
        self.assert_clean(app)
