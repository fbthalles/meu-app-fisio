"""Persistência isolada do legado de joelho; IDs e controle de concorrência compartilhados."""
from copy import deepcopy
from math import isnan
from services.patient_context import gravar_documento
from .clinical import COLECOES, REGIAO, validar


def listar(conn, tipo, paciente, episodio=None, arquivados=False):
    df = conn.read_paciente(COLECOES[tipo], paciente)
    if df.empty:
        return []
    registros = [{k: (None if isinstance(v, float) and isnan(v) else v) for k, v in r.items()} for r in df.to_dict('records')]
    return [r for r in registros if r.get('Paciente') == paciente and r.get('Membro') == REGIAO
            and (episodio is None or r.get('Episodio_ID') == episodio)
            and (arquivados or not r.get('Arquivado', False))]


def salvar(db, estado, tipo, payload, avaliacao=None):
    paciente = estado.get('paciente')
    episodio = estado.get('tornozelo_episodio')
    if estado.get('membro_ativo') != REGIAO:
        raise ValueError('A região ativa mudou. Reabra a ficha antes de salvar.')
    if tipo != 'episodio':
        erros = validar(payload, tipo, paciente, episodio, avaliacao)
        if erros:
            raise ValueError(' '.join(erros))
    elif payload.get('Paciente') != paciente or payload.get('Membro') != REGIAO or not payload.get('Titulo', '').strip():
        raise ValueError('Informe um título para o tratamento do paciente ativo.')
    if estado.get('_paciente_contexto', paciente) != paciente:
        raise ValueError('O contexto do paciente mudou. Reabra a ficha.')
    ident = estado.get('tornozelo_id_' + tipo)
    if ident:
        existente = db.collection(COLECOES[tipo]).document(ident).get().to_dict() or {}
        if existente and (existente.get('Paciente') != paciente or existente.get('Membro') != REGIAO or (tipo != 'episodio' and existente.get('Episodio_ID') != episodio)):
            raise ValueError('O documento pertence a outro contexto. Reabra a ficha.')
    dados = deepcopy({k: v for k, v in payload.items() if not k.startswith('_')})
    dados.setdefault('Arquivado', False)
    dados['Schema_Version'] = 1
    dados['Profissional_ID'] = estado.get('user_email', '')
    gravar_documento(db, COLECOES[tipo], estado, 'tornozelo_id_' + tipo, dados)
    return estado['tornozelo_id_' + tipo]
