"""Pacientes sintéticos e adaptador em memória: nunca conecta ao Firebase."""
from copy import deepcopy
import pandas as pd
from audit_support import MemoryDB
from modules.tornozelo.clinical import REGIAO, COLECOES


class AnkleMemoryConnection:
    def __init__(self, db):
        self.db = db

    def read_paciente(self, colecao, paciente):
        return pd.DataFrame([{**deepcopy(r), '_doc_id': ident, '_versao': self.db.versions[col, ident].rfc3339()}
                             for (col, ident), r in self.db.records.items()
                             if col == colecao and r.get('Paciente') == paciente])

    def read(self, colecao):
        return pd.DataFrame([deepcopy(r) for (col, _), r in self.db.records.items() if col == colecao])


def exemplo(paciente='Paciente fictício tornozelo', episodio='tratamento-a'):
    base = dict(Paciente=paciente, Membro=REGIAO, Episodio_ID=episodio, Data='2026-12-01',
                Lado='Direito', Perfil='Entorse lateral', Tratamento='Entorse lateral fictícia', Arquivado=False)
    av = dict(base, QP='Dor ao descer escadas após entorse fictícia', HMA='Inversão durante caminhada em 28/11/2026.',
              Diagnostico='Entorse lateral — cenário sintético', Cirurgia='Sem cirurgia', Antecedentes='Uma entorse prévia',
              Objetivo='Descer 20 degraus e retornar à corrida',
              Restricoes={'Carga': 'Carga total', 'Testes_Carga': True, 'Impacto': False, 'Orientacoes': 'Cenário fictício: testes em carga autorizados; sem impacto.'},
              Dor=4., Dor_24h=6., Percepcao_Funcao=45., Meta_Pct=30., GROC=0, PASS='Não', Confianca=4.,
              Mapa_Dor={'Direito': ['Maléolo lateral', 'Seio do tarso'], 'Esquerdo': []},
              Bandeiras=['Medo de movimento / baixa confiança'], Triagem='Sem alteração neurovascular no cenário.',
              Inspecao='Marcha antálgica leve, edema lateral.', Trofismo='Discreta hipotrofia de panturrilha direita.',
              Edema={'Figura de oito': {'Direito': 54., 'Esquerdo': 51.}},
              Perimetria={'Panturrilha': {'Direito': 34., 'Esquerdo': 36.}}, Protocolo_Perimetria='10 cm abaixo da tuberosidade tibial.',
              ADM={'Dorsiflexão': {'Direito': 5., 'Esquerdo': 15.}, 'Flexão plantar': {'Direito': 35., 'Esquerdo': 45.}, 'Inversão': {'Direito': 20., 'Esquerdo': 30.}, 'Eversão': {'Direito': 10., 'Esquerdo': 15.}},
              Protocolo_ADM='Goniometria ativa, joelho flexionado; mesma posição bilateral.',
              Lunge={'Joelho à parede': {'Direito': 4., 'Esquerdo': 10.}},
              Dinamometria={'Eversão': {'Direito': 12., 'Esquerdo': 16.}, 'Dorsiflexão': {'Direito': 18.}},
              Dinamometria_Unidade='kgf', Protocolo_Dinamometria='Isométrico estabilizado; melhor de 3 tentativas.',
              Forca_Manual={'Eversão': {'Direito': 4., 'Esquerdo': 5.}},
              Testes_Especiais={'Gaveta anterior': {'Direito': 'Positivo', 'Esquerdo': 'Negativo', 'Observacoes': 'Cenário sintético.'}},
              Triagem_Ottawa='Não aplicável',
              Gestos={'Descer escadas': {'Estado': 'Realizado', 'Dor': 5., 'Capacidade': 10., 'Unidade': 'Degraus', 'Condicoes': 'Com corrimão'}, 'Correr': {'Estado': 'Não liberado'}},
              Resistencia={'Elevação unipodal do calcanhar': {'Direito': 8., 'Esquerdo': 20.}}, Protocolo_Resistencia='Cadência controlada, apoio leve dos dedos.',
              Equilibrio={'Apoio unipodal': {'Direito': 15., 'Esquerdo': 30.}}, Protocolo_Equilibrio='Olhos abertos, solo firme.',
              Saltos={}, Notas_Funcionais='Apreensão no lado direito.', Sono='Acordou com dor',
              Exames='Radiografia fictícia sem lesão óssea.', Questionarios={'FAAM — atividades diárias (%)': {'Valor': 65., 'Versao': 'FAAM-Brasil', 'Origem': 'Resultado sintético transcrito'}},
              Conduta='Exemplo fictício de acompanhamento de mobilidade e carga.')
    sessoes = []
    for ident, data, dor, funcao, groc in [('sessao-a', '2026-12-02', 3., 55., 2), ('sessao-b', '2026-12-05', 0., 75., 5)]:
        s = dict(base, Data=data, Avaliacao_ID='avaliacao-a', Dor=dor, Dor_24h=dor+1, Percepcao_Funcao=funcao, GROC=groc,
                 Restricoes=deepcopy(av['Restricoes']), Confianca=7., Sono='Sem interrupções por dor', PASS='Sim',
                 ADM={'Dorsiflexão': {'Direito': 8. if dor else 12., 'Esquerdo': 15.}, 'Flexão plantar': {'Direito': 40., 'Esquerdo': 45.}},
                 Lunge={'Joelho à parede': {'Direito': 6. if dor else 8., 'Esquerdo': 10.}},
                 Edema={'Figura de oito': {'Direito': 52., 'Esquerdo': 51.}},
                 Gestos={'Descer escadas': {'Estado': 'Realizado', 'Dor': dor, 'Capacidade': 20., 'Unidade': 'Degraus', 'Condicoes': 'Com corrimão'}, 'Correr': {'Estado': 'Não liberado'}},
                 Conduta='Sessão fictícia para validação.', _doc_id=ident)
        sessoes.append(s)
    av['_doc_id'] = 'avaliacao-a'
    return av, sessoes


def banco_exemplo(com_sessoes=True):
    db = MemoryDB()
    av, sessoes = exemplo()
    episodio = dict(Paciente=av['Paciente'], Membro=REGIAO, Titulo=av['Tratamento'], Lado=av['Lado'], Perfil=av['Perfil'], Data=av['Data'], Arquivado=False)
    db.collection(COLECOES['episodio']).document('tratamento-a').set(episodio)
    db.collection(COLECOES['avaliacao']).document(av['_doc_id']).set({k: v for k, v in av.items() if not k.startswith('_')})
    if com_sessoes:
        for s in sessoes:
            db.collection(COLECOES['sessao']).document(s['_doc_id']).set({k: v for k, v in s.items() if not k.startswith('_')})
    return db
