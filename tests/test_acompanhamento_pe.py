import unittest
from copy import deepcopy
from ankle_support import exemplo
from modules.tornozelo.acompanhamento import (
    blocos, comparar_forca, comparar_gesto, pontos_revisao, variacoes,
)


class TestAcompanhamento(unittest.TestCase):
    def setUp(self):
        self.av, self.ss = exemplo()

    def test_zero_e_ausencia(self):
        atual = self.ss[-1]
        self.assertEqual(blocos(self.av, atual)[0]['estado'], 'Registrado')
        self.assertEqual(blocos(self.av, dict(atual, Dor=None))[0]['estado'], 'Parcial')
        self.assertEqual(blocos({}, {})[2]['estado'], 'Pendente')
        self.assertEqual(variacoes(self.ss)[0][2:], (3, 3, 0))
        self.assertEqual(variacoes(self.ss[:1])[0][2:], (3, None, 3))

    def test_dor_e_mudanca_de_quantidade_e_apoio(self):
        gesto = self.ss[-1]['Gestos']['Descer escadas']
        gesto.update(Capacidade=30, Condicoes='Sem apoio')
        anterior, resumo = comparar_gesto(self.ss, 'Descer escadas')
        self.assertEqual(anterior[0], 1)
        self.assertIn('de 3/10 para 0/10', resumo)
        self.assertIn('de 20 para 30 degraus', resumo)
        self.assertIn('condições mudaram', resumo)
        gesto.update(Unidade='Minutos')
        self.assertIn('Unidades diferentes', comparar_gesto(self.ss, 'Descer escadas')[1])
        gesto.update(Estado='Incapaz de realizar')
        self.assertNotIn('0/10', comparar_gesto(self.ss, 'Descer escadas')[1])
        self.assertNotIn('Maior dor', str(pontos_revisao(self.av, self.ss)))

    def test_forca_respeita_datas_tratamento_e_protocolo(self):
        av = deepcopy(self.av)
        av['Data'] = '2026-12-10'
        av['Dinamometria']['Eversão'].pop('Esquerdo')
        inicio, linhas, aviso = comparar_forca([self.av, av], av)
        self.assertEqual(inicio, self.av)
        self.assertEqual(aviso, '')
        self.assertEqual(next(r for r in linhas if r['Movimento']=='Eversão')['LSI de referência'], 'Não medido')
        self.assertIsNone(comparar_forca([self.av, av], self.av)[0])
        self.assertIsNone(comparar_forca([dict(self.av, Episodio_ID='outro')], av)[0])
        self.assertIn('Unidade', comparar_forca([self.av], dict(av, Dinamometria_Unidade='N'))[2])
        self.assertIsNone(comparar_forca([self.av], dict(av, Protocolo_Dinamometria='outro'))[0])
        _, bilateral, _ = comparar_forca([], dict(av, Lado='Bilateral'))
        self.assertNotIn('LSI de referência', bilateral[0])

    def test_revisao_restricao_e_variacao_sem_dados_futuros(self):
        self.ss[-1]['Dor'] = 7
        self.assertIn('de 3/10 para 7/10', str(pontos_revisao(self.av, self.ss)))
        self.assertNotIn('7/10', str(pontos_revisao(self.av, self.ss[:1])))
        self.assertIn('Sem autorização de impacto', str(pontos_revisao(self.av, self.ss)))
