"""Percurso da entrada comum até as fichas reais, em banco sintético."""
from contextlib import ExitStack
import sys
from types import ModuleType
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from ankle_support import AnkleMemoryConnection, banco_exemplo
from modules.tornozelo.clinical import COLECOES, REGIAO
from services.anamnese import sugerir_regiao


class TestAnamnese(unittest.TestCase):
    def test_sugestao_local_e_ambiguidade(self):
        for qp, historia, esperado in [
            ('Dor ao descer escada', '', None), ('Dói ao ficar em pé', '', None),
            ('Dor após o jogo', 'Torci o tornozelo', REGIAO), ('Dor no pé esquerdo', '', REGIAO),
            ('Instabilidade', 'Reconstrução do LCA', 'Joelho'),
            ('Dor no joelho', 'Torci o tornozelo também', None), ('Manguito rotador', '', None),
        ]:
            with self.subTest(qp=qp, historia=historia):
                self.assertEqual(sugerir_regiao(qp, historia), esperado)

    def setUp(self):
        self.db = banco_exemplo()
        self.invalidacoes = []
        fake = ModuleType('firebase_client')
        fake.db = self.db
        fake.conn = AnkleMemoryConnection(self.db)
        fake.invalidar_cache = lambda *a: self.invalidacoes.append(a)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(sys.modules, {'firebase_client': fake}))
        for nome in ('ui_dados_paciente', 'modulo_avaliacao', 'modules.tornozelo.ui'):
            sys.modules.pop(nome, None)
        stack.enter_context(patch.object(st, 'segmented_control'))
        del st.segmented_control
        self.app = AppTest.from_file('streamlit_app.py', default_timeout=30)
        self.app.secrets['GENUA_EMULADOR'] = False
        self.app.session_state['user_email'] = 'teste@example.invalid'

    def campo(self, tipo, nome):
        return next(w for w in getattr(self.app, tipo) if w.label == nome)

    def test_novo_cadastro_abre_anamnese(self):
        self.app.run()
        self.campo('text_input', 'Nome Completo *').set_value('Paciente QA')
        self.campo('button', 'Salvar cadastro e iniciar anamnese').click().run()
        self.assertEqual(self.campo('selectbox', 'Buscar paciente').value, 'Paciente QA')
        self.assertEqual(self.campo('text_input', 'Queixa principal').value, '')
        self.assertFalse(self.app.exception)

    def test_anamnese_joelho_pelo_diagnostico(self):
        self.db.collection('Cadastro').document('qa').set({'Nome': 'Paciente QA'})
        self.app.run()
        self.campo('selectbox', 'Buscar paciente').select('Paciente QA').run()
        self.campo('text_input', 'Queixa principal').set_value('Dor ao descer escadas')
        self.campo('text_area', 'História e mecanismo da lesão').set_value('Início durante corrida')
        self.campo('text_input', 'Diagnóstico de encaminhamento deste atendimento').set_value('Condropatia patelar').run()
        self.assertEqual(self.campo('radio', 'Ficha a abrir').value, 'Joelho')
        self.campo('radio', 'Ficha a abrir').set_value('Joelho').run()
        self.campo('selectbox', 'Lado do tratamento').select('Esquerdo').run()
        self.campo('button', 'Confirmar e abrir avaliação de joelho').click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.campo('text_input', 'Queixa Principal (QP) *').value, 'Dor ao descer escadas')
        self.assertEqual(self.campo('text_area', 'História da Moléstia Atual (HMA) *').value, 'Início durante corrida')
        self.assertEqual(self.campo('text_input', 'Diagnóstico de encaminhamento').value, 'Condropatia patelar')
        self.assertEqual(self.campo('selectbox', '🦵 Lado Acometido Principal *').value, 'Esquerdo')
        payload = self.app.session_state['_payload_avaliacao_atual']
        self.assertEqual(payload['Diagnostico'], 'Condropatia patelar')
        self.assertEqual(payload['Diagnostico_Clinico'], 'Condropatia patelar')

    def test_novo_episodio_sem_editar_o_anterior(self):
        paciente = 'Paciente fictício tornozelo'
        self.db.collection('Cadastro').document('pac').set({'Nome': paciente})
        antes = dict(self.db.records)
        self.app.run()
        self.campo('selectbox', 'Buscar paciente').select(paciente).run()
        self.assertFalse(any(w.label == 'Queixa principal' for w in self.app.text_input))
        self.campo('toggle', 'Iniciar novo tratamento').set_value(True).run()
        self.campo('text_input', 'Queixa principal').set_value('Dor no tornozelo esquerdo')
        self.campo('text_area', 'História e mecanismo da lesão').set_value('Torção ontem')
        self.campo('text_input', 'Qual atividade o paciente quer retomar?').set_value('Correr').run()
        self.assertEqual(self.campo('radio', 'Ficha a abrir').value, REGIAO)
        self.campo('selectbox', 'Lado do tratamento').select('Esquerdo')
        self.campo('selectbox', 'Condição principal').select('Entorse lateral').run()
        self.assertEqual(self.db.records, antes)
        self.campo('button', 'Confirmar e abrir avaliação de tornozelo e pé').click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.campo('text_input', 'Queixa principal *').value, 'Dor no tornozelo esquerdo')
        self.assertEqual(self.campo('text_area', 'História, mecanismo e data da lesão').value, 'Torção ontem')
        self.assertEqual(self.campo('text_input', 'Objetivo funcional do paciente').value, 'Correr')
        ident = self.app.session_state['tornozelo_episodio']
        self.assertNotEqual(ident, 'tratamento-a')
        self.assertEqual(self.db.records[COLECOES['episodio'], ident]['Lado'], 'Esquerdo')
        self.assertIn((COLECOES['episodio'], paciente), self.invalidacoes)
        self.assertTrue(all(self.db.records[k] == v for k, v in antes.items()))

    def test_continuar_tratamento_permite_abrir_painel_direto(self):
        paciente = 'Paciente fictício tornozelo'
        self.db.collection('Cadastro').document('pac').set({'Nome': paciente})
        self.app.run()
        self.campo('selectbox', 'Buscar paciente').select(paciente).run()
        self.campo('button', '📊 Abrir painel').click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(self.app.session_state['membro_ativo'], REGIAO)
        self.assertEqual(self.app.session_state['modulo_ativo'], 'Painel Analítico 📊')

    def test_laudo_tornozelo_tem_regras_a4_e_botao_impressao(self):
        from ankle_support import exemplo
        from modules.tornozelo.report import gerar_laudo
        av, ss = exemplo()
        html = gerar_laudo(av['Paciente'], av, ss)
        self.assertIn('@page{size:A4 portrait', html)
        self.assertIn('class="action-bar no-print"', html)
        self.assertIn('window.print()', html)


    def test_cadastro_antecipa_sugestao_sem_criar_tratamento(self):
        self.db.collection('Cadastro').document('qa').set({'Nome': 'Paciente QA', 'Diagnostico_Clinico': 'Entorse lateral do tornozelo direito'})
        antes = dict(self.db.records)
        self.app.run()
        self.assertFalse(any(w.label == 'Nome Completo *' for w in self.app.text_input))
        self.campo('button', 'Paciente QA').click().run()
        self.assertEqual(self.campo('radio', 'Ficha a abrir').value, REGIAO)
        self.assertEqual(self.campo('selectbox', 'Lado do tratamento').value, 'Direito')
        self.assertEqual(self.campo('selectbox', 'Condição principal').value, 'Entorse lateral')
        self.assertTrue(self.campo('button', 'Confirmar e abrir avaliação de tornozelo e pé').disabled)
        self.assertEqual(self.db.records, antes)
        self.campo('text_input', 'Queixa principal').input('Dor no joelho esquerdo').run()
        self.assertIsNone(self.campo('radio', 'Ficha a abrir').value)
        self.assertEqual(self.db.records, antes)

    def test_regiao_indisponivel_e_rascunho_isolado(self):
        for nome in ['QA1', 'QA2']:
            self.db.collection('Cadastro').document(nome).set({'Nome': nome})
        antes = dict(self.db.records)
        self.app.run()
        self.campo('button', 'QA1').click().run()
        self.campo('text_input', 'Queixa principal').input('Tendinopatia de ombro').run()
        self.assertIsNone(self.campo('radio', 'Ficha a abrir').value)
        self.campo('button', 'Guardar rascunho nesta sessão').click().run()
        self.campo('selectbox', 'Buscar paciente').select('QA2').run()
        self.assertEqual(self.campo('text_input', 'Queixa principal').value, '')
        self.campo('selectbox', 'Buscar paciente').select('QA1').run()
        self.assertEqual(self.campo('text_input', 'Queixa principal').value, 'Tendinopatia de ombro')
        self.assertEqual(self.db.records, antes)
        self.assertFalse(self.app.exception)

    def test_mapa_bilateral_e_clique_fora(self):
        from modules.tornozelo.mapa import zona_clicada
        for x, lado in [(91, 'Direito'), (139, 'Esquerdo')]:
            clique = dict(x=2*x, y=222, width=460, height=500)
            self.assertEqual(zona_clicada(clique, lado), 'Maléolo lateral')
            self.assertIsNone(zona_clicada(dict(clique, x=0), lado))

    def test_cadastros_com_campos_diferentes(self):
        from ia_clinica import normalizar_diagnostico
        self.db.collection('Cadastro').document('a').set({'Nome': 'Antigo'})
        self.db.collection('Cadastro').document('b').set({'Nome': 'Novo', 'Diagnostico_Clinico': 'Entorse do tornozelo', 'Telefone': '123'})
        self.app.run()
        self.campo('button', 'Antigo').click().run()
        self.assertEqual(self.campo('text_input', 'Diagnóstico Clínico / Médico').value, '')
        self.assertEqual(self.campo('text_input', 'Telefone (WhatsApp)').value, '')
        self.assertEqual(normalizar_diagnostico(float('nan')), normalizar_diagnostico(''))
        self.assertFalse(self.app.exception)
