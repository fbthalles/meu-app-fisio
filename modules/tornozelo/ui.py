"""Interface do tornozelo. Mesmo fluxo do GENUA, conteúdo clínico próprio."""
import copy
import json
import secrets
from datetime import date, datetime
import pandas as pd
import altair as alt
import streamlit as st
from config import CORES_GENUA, cabecalho, secao, ABAS_AVALIACAO, ABAS_PAINEL, objetivo_paciente, indicadores, cabecalho_laudo, titulo
from firebase_client import conn, db, invalidar_cache
from services.patient_context import preparar_contexto_paciente
from . import clinical as c
from .repository import listar, salvar


def _ler(tipo, episodio=None, arquivados=False):
    try:
        return listar(conn, tipo, st.session_state.paciente, episodio, arquivados)
    except Exception:
        st.error('Não foi possível carregar os registros. Recarregue antes de editar ou criar uma ficha.')
        st.stop()


def tratamento_ativo():
    preparar_contexto_paciente(st.session_state)
    episodios = _ler('episodio')
    por_id = {r['_doc_id']: r for r in episodios}
    selecionado = (st.session_state.pop('tornozelo_abrir_episodio', None)
                   or st.session_state.get('tornozelo_episodio') or st.query_params.get('ep'))
    if not selecionado and len(por_id) == 1:
        selecionado = next(iter(por_id))
    if selecionado not in por_id:
        st.info('Volte a Pacientes e selecione o tratamento de tornozelo e pé.')
        st.stop()
    st.session_state['tornozelo_episodio'] = selecionado
    if st.query_params.get('ep') != selecionado:
        st.query_params['ep'] = selecionado
    return por_id[selecionado]


def _data(valor):
    return c.data_registro(valor).strftime('%d/%m/%Y')


def _editor(tipo, dados_iniciais=None):
    registros = _ler(tipo, st.session_state.tornozelo_episodio)
    registros.sort(key=lambda x: (c.data_registro(x.get('Data')), x['_doc_id']), reverse=True)
    por_id = {r['_doc_id']: r for r in registros}
    seletor = 'tornozelo_escolha_' + tipo
    pendente = st.session_state.pop('tornozelo_selecionar_' + tipo, None)
    if pendente in por_id:
        st.session_state[seletor] = pendente
    opcoes = ['novo'] + list(por_id)
    if tipo == 'sessao' and st.session_state.pop('novo_checkin_episodio', None) == st.session_state.tornozelo_episodio:
        st.session_state[seletor] = 'novo'
    if st.session_state.get(seletor) not in opcoes:
        st.session_state[seletor] = 'novo' if tipo == 'sessao' else next(iter(por_id), 'novo')
    rotulos = {ident: f"Editar {'sessão' if tipo == 'sessao' else 'avaliação'} {i} · {_data(por_id[ident]['Data'])}"
               for i, ident in enumerate(reversed(por_id), 1)}
    escolha = st.selectbox('Avaliação' if tipo == 'avaliacao' else 'Sessão', opcoes,
        format_func=lambda x: ('➕ Nova avaliação' if tipo == 'avaliacao' else '➕ Nova sessão') if x == 'novo' else rotulos[x], key=seletor)
    contexto = (tipo, escolha, st.session_state.tornozelo_episodio)
    if st.session_state.get('tornozelo_editor_contexto') != contexto:
        for k in list(st.session_state):
            if k.startswith(('tornozelo_widget:', 'tornozelo_payload', 'tornozelo_hash', 'tornozelo_erro', 'tornozelo_ultimo')):
                del st.session_state[k]
        st.session_state['tornozelo_editor_contexto'] = contexto
        st.session_state['tornozelo_editor_token'] = secrets.token_hex(8)
        st.session_state['tornozelo_editor_dados'] = copy.deepcopy(por_id.get(escolha, {}) or (dados_iniciais if not registros else {}) or {})
        idkey = 'tornozelo_id_' + tipo
        st.session_state[idkey] = None if escolha == 'novo' else escolha
        st.session_state[idkey + '_versoes'] = {escolha: por_id[escolha]['_versao']} if escolha != 'novo' else {}
    return copy.deepcopy(st.session_state['tornozelo_editor_dados']), escolha


def _seletor_data(tipo, iniciais=None):
    with st.container(border=True, key='ficha_seletor_' + tipo):
        registro, calendario = st.columns([2.5, 1])
        with registro:
            dados, escolha = _editor(tipo, iniciais)
        with calendario:
            data = st.date_input('Data da avaliação' if tipo == 'avaliacao' else 'Data da sessão',
                                 value=c.data_registro(dados['Data']) if dados.get('Data') else date.today(),
                                 format='DD/MM/YYYY', key=_key('data'))
        if escolha == 'novo':
            st.caption('Salve a nova ficha antes de trocar de tela. Depois, as alterações serão salvas automaticamente.')
    return dados, escolha, data


def _key(campo):
    return f"tornozelo_widget:{st.session_state['tornozelo_editor_token']}:{campo}"


def _text(label, dados, campo, area=False):
    func = st.text_area if area else st.text_input
    return func(label, value=str(dados.get(campo) or ''), key=_key(campo))


def _select(label, opcoes, valor, campo):
    return st.selectbox(label, opcoes, index=opcoes.index(valor) if valor in opcoes else 0,
                        format_func=lambda v: 'Não informado' if v is None else str(v), key=_key(campo))


def _num(label, valor, campo, minimo=0., maximo=10000., passo=1., disabled=False):
    return st.number_input(label, min_value=float(minimo), max_value=float(maximo),
                           value=c.numero(valor, minimo, maximo), step=float(passo),
                           placeholder='Não medido', key=_key(campo), disabled=disabled)


def _bilateral(dados, campos, prefixo, permitido=True):
    resultado = {}
    for nome, unidade, minimo, maximo in campos:
        a, b = st.columns(2)
        med = dados.get(nome) or {}
        for lado, col in [('Direito', a), ('Esquerdo', b)]:
            with col:
                valor = _num(f'{nome} — {lado} ({unidade})', med.get(lado), f'{prefixo}:{nome}:{lado}', minimo, maximo, .5, disabled=not permitido)
                if valor is not None and permitido:
                    resultado.setdefault(nome, {})[lado] = valor
    return resultado


def _mapa_dor(dados):
    from streamlit_image_coordinates import streamlit_image_coordinates
    from .mapa import desenho, zona_clicada
    secao('🎯 Mapa de dor', 'Toque nos números para marcar ou retirar uma zona. Também é possível escolher pela lista.')
    zonas = {}
    for coluna, lado in zip(st.columns(2), ['Direito', 'Esquerdo']):
        with coluna:
            st.markdown(f'**{lado}**')
            chave = _key('mapa:' + lado)
            inicial = (dados.get('Mapa_Dor') or {}).get(lado, [])
            marcadas = list(st.session_state.get(chave, inicial))
            clique = streamlit_image_coordinates(desenho(lado, marcadas), width=250,
                        key=_key('imagem:' + lado))
            ultimo = _key('clique:' + lado)
            if clique and clique != st.session_state.get(ultimo):
                st.session_state[ultimo] = clique
                zona = zona_clicada(clique, lado)
                if zona:
                    if zona in marcadas:
                        marcadas.remove(zona)
                    else:
                        marcadas.append(zona)
                    st.session_state[chave] = marcadas
                    st.rerun()
            zonas[lado] = st.multiselect('Zonas de dor — ' + lado, c.ZONAS, default=inicial,
                                format_func=lambda z: f'{c.ZONAS.index(z)+1} · {z}', key=chave)
    st.caption('  ·  '.join(f'{i} {z}' for i, z in enumerate(c.ZONAS, 1)))
    return zonas


def _restricoes(dados):
    restr = dados.get('Restricoes') or {}
    st.caption('Registre as orientações vigentes. O aplicativo não concede liberação de carga ou impacto.')
    carga = _select('Carga autorizada', c.CARGAS, restr.get('Carga'), 'carga')
    testes = st.checkbox('Testes funcionais em carga autorizados pelo responsável', value=restr.get('Testes_Carga') is True, key=_key('testes_carga'), disabled=carga in ('Sem carga', 'Não informada'))
    impacto = st.checkbox('Impacto autorizado pelo profissional responsável', value=restr.get('Impacto') is True, key=_key('impacto'), disabled=carga in ('Sem carga', 'Não informada'))
    return {'Carga': carga, 'Testes_Carga': bool(testes and c.carga_liberada({'Carga': carga})), 'Impacto': bool(impacto and testes and c.carga_liberada({'Carga': carga})),
            'Orientacoes': _text('Restrições, órtese, responsável e data da orientação', restr, 'Orientacoes', True)}


def _gestos(dados, restricoes):
    anteriores = dados.get('Gestos') or {}
    selecionados = st.multiselect('Movimentos acompanhados', c.GESTOS, default=[g for g in anteriores if g in c.GESTOS], key=_key('gestos_alvo'))
    gestos = {}
    for nome in selecionados:
        old = anteriores.get(nome) or {}
        with st.expander(nome, expanded=not old or len(selecionados) <= 2):
            permitido = c.gesto_permitido(nome, restricoes)
            if not permitido:
                st.caption('Teste em carga/impacto não liberado conforme as restrições registradas.')
            opcoes = c.ESTADOS_TESTE if permitido else ['Não liberado', 'Não testado']
            estado = _select('Execução', opcoes, old.get('Estado'), 'gesto:' + nome)
            item = {'Estado': estado}
            if estado == 'Realizado':
                dor, quantidade, unidade = st.columns(3)
                with dor:
                    item['Dor'] = _num('Dor durante o gesto (0–10)', old.get('Dor'), 'dor:' + nome, 0, 10)
                with quantidade:
                    item['Capacidade'] = _num('Quantidade executada', old.get('Capacidade'), 'cap:' + nome)
                with unidade:
                    item['Unidade'] = _select('Unidade da quantidade', ['Repetições', 'Degraus', 'Metros', 'Minutos', 'Segundos'], old.get('Unidade'), 'unid:' + nome)
            item['Condicoes'] = st.text_input('Condições do teste, apoio e qualidade do movimento', value=old.get('Condicoes', ''), key=_key('cond:' + nome))
            gestos[nome] = item
    return gestos


def _percepcao(dados):
    a, b = st.columns(2)
    with a:
        funcao = _num('Função percebida do tornozelo/pé (% do normal)', dados.get('Percepcao_Funcao'), 'funcao', 0, 100, 5)
        meta = _num('Proximidade da meta pessoal (%)', dados.get('Meta_Pct'), 'meta', 0, 100, 5)
    with b:
        groc = _select('GROC — mudança percebida desde o início', [None] + list(range(-7, 8)), dados.get('GROC'), 'groc')
        satisfacao = _select('Satisfeito se permanecesse como está hoje? (PASS)', ['Não informado', 'Sim', 'Não'], dados.get('PASS'), 'pass')
        confianca = _num('Confiança no tornozelo/pé (0–10)', dados.get('Confianca'), 'confianca', 0, 10)
    st.caption('Função percebida, meta pessoal e GROC são respostas diferentes. Não são somadas em um escore de recuperação.')
    return {'Percepcao_Funcao': funcao, 'Meta_Pct': meta, 'GROC': groc, 'PASS': satisfacao, 'Confianca': confianca}


def _questionarios(dados):
    st.caption('Registre o resultado do formulário completo aplicado. Esta tela não substitui seus itens, tradução ou instruções de pontuação.')
    anteriores = dados.get('Questionarios') or {}
    opcoes = {'FAAM — atividades diárias (%)': 100, 'FAAM — esporte (%)': 100, 'CAIT (0–30)': 30, 'OMAS (0–100)': 100, 'LEFS original (0–80)': 80}
    ativos = st.multiselect('Instrumentos aplicados', list(opcoes), default=[k for k in anteriores if k in opcoes], key=_key('proms'))
    resultado = {}
    for nome in ativos:
        old = anteriores.get(nome) or {}
        valor = _num(nome, old.get('Valor'), 'prom:' + nome, 0, opcoes[nome])
        versao = st.text_input(f'Versão/idioma e fonte do formulário — {nome}', value=old.get('Versao', ''), key=_key('promv:' + nome))
        if valor is not None:
            resultado[nome] = {'Valor': valor, 'Versao': versao, 'Origem': 'Resultado transcrito de formulário aplicado'}
    return resultado


def _persistir(tipo, payload, avaliacao=None):
    ident = salvar(db, st.session_state, tipo, payload, avaliacao)
    invalidar_cache(c.COLECOES[tipo], st.session_state.get('paciente'))
    st.session_state['tornozelo_editor_dados'] = copy.deepcopy(payload)
    st.session_state['tornozelo_hash'] = json.dumps(payload, sort_keys=True, default=str)
    st.session_state['tornozelo_ultimo'] = datetime.now().strftime('%H:%M:%S')
    return ident


@st.fragment(run_every='5s')
def _autosave(tipo, avaliacao=None):
    payload = st.session_state.get('tornozelo_payload')
    if not payload or not st.session_state.get('tornozelo_autosave'):
        return
    if st.session_state.get('tornozelo_erro'):
        st.warning('Salvamento automático interrompido. Reabra a ficha para carregar a versão atual antes de continuar.')
        return
    # Não cria check-in vazio: a primeira gravação da sessão é explícita.
    if not st.session_state.get('tornozelo_id_' + tipo):
        return
    if c.validar(payload, tipo, st.session_state.get('paciente'), st.session_state.get('tornozelo_episodio'), avaliacao):
        return
    if json.dumps(payload, sort_keys=True, default=str) != st.session_state.get('tornozelo_hash'):
        try:
            _persistir(tipo, payload, avaliacao)
        except Exception as exc:
            st.session_state['tornozelo_erro'] = str(exc)
            st.error(f'Não foi possível salvar: {exc}')
    if st.session_state.get('tornozelo_ultimo'):
        st.caption('Salvo às ' + st.session_state['tornozelo_ultimo'])


def _salvamento(tipo, payload, avaliacao=None):
    st.session_state['tornozelo_payload'] = payload
    if st.session_state.get('tornozelo_id_' + tipo):
        # Abrir um registro não deve sobrescrever os dados com valores padrão da tela.
        st.session_state.setdefault('tornozelo_hash', json.dumps(payload, sort_keys=True, default=str))
        st.checkbox('Salvar alterações automaticamente', value=True, key='tornozelo_autosave')
    if st.button('Salvar avaliação' if tipo == 'avaliacao' else 'Salvar sessão', type='primary', key=_key('salvar'), width='stretch'):
        try:
            ident = _persistir(tipo, payload, avaliacao)
            st.session_state['tornozelo_selecionar_' + tipo] = ident
            st.toast('Registro salvo.')
            st.rerun()
        except Exception as exc:
            st.error(f'Não foi possível salvar: {exc}')
    _autosave(tipo, avaliacao)
    if st.session_state.get('tornozelo_erro'):
        if st.button('Reabrir versão salva', key=_key('reabrir')):
            st.session_state.pop('tornozelo_editor_contexto', None)
            st.rerun()
    if st.session_state.get('tornozelo_id_' + tipo):
        with st.expander('Arquivar este registro'):
            st.caption('O registro sai do painel. Os dados são preservados e podem ser restaurados.')
            confirmar = st.checkbox('Confirmar arquivamento deste registro', key=_key('arquivar_confirmar'))
            if st.button('Arquivar', disabled=not confirmar, key=_key('arquivar')):
                try:
                    _persistir(tipo, {**payload, 'Arquivado': True}, avaliacao)
                    st.session_state.pop('tornozelo_editor_contexto', None)
                    st.session_state.pop('tornozelo_escolha_' + tipo, None)
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
    with st.expander('Registros arquivados'):
        arquivados = [r for r in _ler(tipo, st.session_state.tornozelo_episodio, True) if r.get('Arquivado')]
        for r in arquivados:
            if st.button(f"Restaurar {r['Data']} · {r['_doc_id'][:6]}", key=_key('restaurar:' + r['_doc_id'])):
                # Estado separado preserva a identidade da ficha em edição.
                estado = dict(st.session_state)
                chave = 'tornozelo_id_' + tipo
                estado[chave] = r['_doc_id']
                estado[chave + '_versoes'] = {r['_doc_id']: r['_versao']}
                try:
                    referencia = avaliacao
                    if tipo == 'sessao':
                        referencia = next((a for a in _ler('avaliacao', st.session_state.tornozelo_episodio, True) if a['_doc_id'] == r.get('Avaliacao_ID')), None)
                        if not referencia or referencia.get('Arquivado'):
                            raise ValueError('Restaure primeiro a avaliação de referência desta sessão.')
                    salvar(db, estado, tipo, {k: v for k, v in {**r, 'Arquivado': False}.items() if not k.startswith('_')}, referencia)
                    invalidar_cache(c.COLECOES[tipo], st.session_state.get('paciente'))
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


def _base(episodio, data):
    return {'Paciente': st.session_state.paciente, 'Membro': c.REGIAO, 'Episodio_ID': episodio['_doc_id'],
            'Data': data.isoformat(), 'Lado': episodio['Lado'], 'Perfil': episodio['Perfil'], 'Tratamento': episodio['Titulo']}


def render_avaliacao(episodio=None):
    cabecalho('Avaliação inicial', 'História, exame físico, função e objetivos do tratamento.')
    episodio = episodio or tratamento_ativo()
    dados, escolha, data = _seletor_data('avaliacao', episodio.get('Anamnese_Inicial'))
    payload = _base(episodio, data)
    tabs = st.tabs(ABAS_AVALIACAO)
    with tabs[0], st.container(border=True, key='ficha_av_tornozelo_0'):
        secao('🗣️ Histórico clínico', f"{episodio['Perfil']} · {episodio['Lado']}")
        payload['QP'] = _text('Queixa principal *', dados, 'QP')
        payload['HMA'] = _text('História, mecanismo e data da lesão', dados, 'HMA', True)
        payload['Diagnostico'] = _text('Diagnóstico e estruturas envolvidas', dados, 'Diagnostico')
        payload['Cirurgia'] = _text('Cirurgia, data, fixação e imobilização', dados, 'Cirurgia', True)
        payload['Antecedentes'] = _text('Entorses anteriores, falseios, tratamentos e comorbidades', dados, 'Antecedentes', True)
        payload['Objetivo'] = _text('Objetivo funcional do paciente', dados, 'Objetivo')
        secao('🎯 Objetivo e percepção do paciente')
        payload.update(_percepcao(dados))
        payload['Conduta'] = _text('Conduta e plano do fisioterapeuta', dados, 'Conduta', True)
    with tabs[1], st.container(border=True, key='ficha_av_tornozelo_1'):
        secao('💥 Intensidade e comportamento da dor')
        a, b = st.columns(2)
        with a:
            payload['Dor'] = _num('Dor atual (0–10)', dados.get('Dor'), 'dor', 0, 10)
        with b:
            payload['Dor_24h'] = _num('Pior dor nas últimas 24 horas (0–10)', dados.get('Dor_24h'), 'dor24', 0, 10)
        payload['Mapa_Dor'] = _mapa_dor(dados)
        payload['Sintomas'] = _text('Sintomas, fatores de piora e alívio', dados, 'Sintomas', True)
    with tabs[2], st.container(border=True, key='ficha_bandeiras_pe'):
        secao('🚩 Bandeiras e triagem')
        flags = ['Trauma com suspeita de fratura / avaliação médica pendente', 'Alteração de sensibilidade, perfusão ou temperatura', 'Ferida / sinais sistêmicos ou de infecção', 'Suspeita clínica de trombose', 'Dor desproporcional ou evolução atípica', 'Medo de movimento / baixa confiança', 'Dificuldade de adesão / barreiras sociais']
        payload['Bandeiras'] = st.multiselect('Achados que exigem atenção', flags, default=dados.get('Bandeiras', []), key=_key('flags'))
        payload['Triagem'] = _text('Triagem, avaliação neurovascular, encaminhamentos e conduta frente às bandeiras', dados, 'Triagem', True)
        payload['Sono'] = _select('Sono', ['Não informado', 'Sem interrupções por dor', 'Acordou com dor', 'Sono muito prejudicado'], dados.get('Sono'), 'sono')
        payload['Triagem_Ottawa'] = _select('Regras de Ottawa — resultado da triagem clínica, quando aplicável', ['Não avaliado', 'Não aplicável', 'Indicação de imagem / encaminhamento', 'Sem indicação pela regra'], dados.get('Triagem_Ottawa'), 'ottawa')
        st.caption('O profissional registra a classificação de Ottawa após a triagem.')
        secao('Orientações e restrições')
        payload['Restricoes'] = _restricoes(dados)
    with tabs[3], st.container(border=True, key='ficha_av_tornozelo_2'):
        secao('📐 Inspeção e perimetria')
        payload['Inspecao'] = _text('Marcha, alinhamento, pele, edema, equimose e palpação', dados, 'Inspecao', True)
        payload['Trofismo'] = _text('Sinais de hipotrofismo — localização e lado', dados, 'Trofismo', True)
        payload['Edema'] = _bilateral(dados.get('Edema') or {}, [('Figura de oito', 'cm', 0, 150)], 'edema')
        payload['Perimetria'] = _bilateral(dados.get('Perimetria') or {}, [('Panturrilha', 'cm', 0, 100)], 'perimetria')
        payload['Protocolo_Perimetria'] = _text('Referências anatômicas, posição e distância para repetir a medida', dados, 'Protocolo_Perimetria')
        secao('Amplitude de movimento')
        payload['ADM'] = _bilateral(dados.get('ADM') or {}, [(m, '°', -30 if m == 'Dorsiflexão' else 0, 100) for m in c.MOVIMENTOS], 'adm')
        payload['Protocolo_ADM'] = _text('Posição, joelho flexionado/estendido, medida ativa/passiva e instrumento', dados, 'Protocolo_ADM')
        payload['Lunge'] = _bilateral(dados.get('Lunge') or {}, [('Joelho à parede', 'cm', 0, 40)], 'lunge', permitido=payload['Restricoes']['Testes_Carga'])
        payload['Notas_ADM'] = _text('Dor, compensações e limitações da avaliação', dados, 'Notas_ADM', True)
    with tabs[4], st.container(border=True, key='ficha_av_tornozelo_3'):
        secao('💪 Dinamometria e simetria')
        payload['Dinamometria_Unidade'] = _select('Unidade do dinamômetro', ['kgf', 'N'], dados.get('Dinamometria_Unidade'), 'unidade_din')
        if dados.get('Dinamometria_Unidade') and dados['Dinamometria_Unidade'] != payload['Dinamometria_Unidade']:
            st.info('A troca da unidade não converte os valores. Confira as medidas do instrumento antes de salvar.')
        payload['Protocolo_Dinamometria'] = _text('Instrumento, estabilização, posição e método (melhor tentativa/média)', dados, 'Protocolo_Dinamometria', True)
        payload['Dinamometria'] = _bilateral(dados.get('Dinamometria') or {}, [(m, payload['Dinamometria_Unidade'], 0, 3000) for m in c.MOVIMENTOS], 'din')
        if payload['Dinamometria']:
            for movimento, coluna in zip(c.MOVIMENTOS, st.columns(len(c.MOVIMENTOS))):
                valores = payload['Dinamometria'].get(movimento, {})
                lsi = c.simetria(valores.get('Direito'), valores.get('Esquerdo'), episodio['Lado'])
                coluna.metric('LSI · ' + movimento, f'{lsi:.1f}%' if lsi is not None else '—')
            st.caption('A simetria requer os dois lados, uma referência maior que zero e um lado acometido unilateral.')
        secao('Força manual')
        payload['Forca_Manual'] = _bilateral(dados.get('Forca_Manual') or {}, [(m, '0–5', 0, 5) for m in c.MOVIMENTOS], 'forca')
        payload['Notas_Forca'] = _text('Dor durante a força e observações', dados, 'Notas_Forca', True)
    with tabs[4], st.container(border=True, key='ficha_av_tornozelo_4'):
        secao('🔎 Testes especiais')
        st.caption('Registro do exame realizado pelo fisioterapeuta. Nenhum teste isolado gera diagnóstico automático. Respeite as restrições vigentes.')
        payload['Testes_Especiais'] = {}
        estados = ['Não testado', 'Não liberado', 'Negativo', 'Positivo', 'Inconclusivo']
        for teste in c.TESTES_ESPECIAIS:
            with st.expander(teste):
                old = (dados.get('Testes_Especiais') or {}).get(teste) or {}
                res = {}
                for lado in ['Direito', 'Esquerdo']:
                    res[lado] = _select(lado, estados, old.get(lado), 'especial:' + teste + lado)
                res['Observacoes'] = st.text_input('Dor, laxidade, técnica e observações', value=old.get('Observacoes', ''), key=_key('obs_especial:' + teste))
                payload['Testes_Especiais'][teste] = res
    with tabs[4], st.container(border=True, key='ficha_av_tornozelo_5'):
        secao('🏃 Relacional funcional e equilíbrio')
        payload['Gestos'] = _gestos(dados, payload['Restricoes'])
        payload['Resistencia'] = _bilateral(dados.get('Resistencia') or {}, [('Elevação unipodal do calcanhar', 'repetições', 0, 200)], 'resistencia', permitido=payload['Restricoes']['Testes_Carga'])
        payload['Protocolo_Resistencia'] = _text('Cadência, amplitude, apoio e motivo de interrupção', dados, 'Protocolo_Resistencia')
        payload['Equilibrio'] = _bilateral(dados.get('Equilibrio') or {}, [('Apoio unipodal', 's', 0, 600), ('Alcance anterior', 'cm', 0, 200), ('Alcance posteromedial', 'cm', 0, 200), ('Alcance posterolateral', 'cm', 0, 200)], 'equilibrio', permitido=payload['Restricoes']['Testes_Carga'])
        payload['Protocolo_Equilibrio'] = _text('Teste utilizado, olhos abertos/fechados, superfície e condições', dados, 'Protocolo_Equilibrio')
        if payload['Restricoes']['Impacto']:
            payload['Saltos'] = _bilateral(dados.get('Saltos') or {}, [('Side hop', 's', 0, 600), ('Figure-of-eight hop', 's', 0, 600)], 'saltos')
        else:
            payload['Saltos'] = {}
            st.info('Testes com saltos ficam disponíveis quando houver autorização de impacto registrada.')
        payload['Notas_Funcionais'] = _text('Qualidade do movimento, apreensão e observações funcionais', dados, 'Notas_Funcionais', True)
    with tabs[5], st.container(border=True, key='ficha_av_tornozelo_6'):
        secao('🩻 Exames complementares')
        payload['Exames'] = _text('Exames de imagem — tipo, data, resultado e indicação', dados, 'Exames', True)
    with tabs[6], st.container(border=True, key='ficha_questionarios_pe'):
        secao('📋 Questionários')
        payload['Questionarios'] = _questionarios(dados)
        with st.expander('📚 Referências clínicas'):
            for nome, url in c.FONTES:
                st.markdown(f'[{nome}]({url})')
    _salvamento('avaliacao', payload)
    from .report import gerar_laudo
    st.download_button('Exportar avaliação — HTML / impressão em PDF', gerar_laudo(st.session_state.paciente, payload, []), file_name='Avaliacao_Tornozelo_GENUA.html', mime='text/html', key=_key('exportar'))


def _escala(rotulo, campo, anterior, minimo=0, maximo=10, unidade='', bloqueado=False):
    """Primeira posição corresponde a uma medida ausente. Zero é selecionável."""
    valor = c.numero(anterior, minimo, maximo)
    opcoes = list(range(minimo, maximo+1))
    if valor is not None and valor not in opcoes:
        opcoes = sorted(opcoes + [valor])

    def legenda(n):
        if n == '—':
            return n
        return (f'{n:+g}' if minimo < 0 and n > 0 else f'{n:g}') + unidade

    resposta = st.select_slider(rotulo, options=['—'] + opcoes, value=valor if valor is not None else '—',
                                 format_func=legenda, key=_key(campo), disabled=bloqueado)
    return None if resposta == '—' or bloqueado else resposta


def _alternativas(rotulo, opcoes, valor, campo):
    return st.radio(rotulo, opcoes, index=opcoes.index(valor) if valor in opcoes else 0,
                    key=_key(campo), horizontal=True)


def _sinais_sessao(dados, avaliacao, payload, anterior):
    secao('📐 Sinais clínicos e mobilidade', 'Use a primeira posição (—) quando não houver medida. Se o paciente está sem dor, marque 0.')
    a, b = st.columns(2, gap='large')
    with a:
        payload['Dor'] = _escala('🔥 Dor atual (0–10)', 'dor', dados.get('Dor'))
        payload['Dor_24h'] = _escala('📉 Pior dor nas últimas 24 horas (0–10)', 'dor24', dados.get('Dor_24h'))
        if anterior:
            st.caption(f"Anterior · {_data(anterior['Data'])}　 Dor {_valor(anterior.get('Dor'), '/10')}　 Pior em 24h {_valor(anterior.get('Dor_24h'), '/10')}")
    with b:
        payload['Sono'] = _alternativas('🌙 Sono na última noite', ['Não informado', 'Sem interrupções por dor', 'Acordou com dor', 'Sono muito prejudicado'], dados.get('Sono'), 'sono')
        payload['Resposta_24h'] = st.text_area('💬 Resposta à sessão anterior em 24h', value=dados.get('Resposta_24h') or '',
                                               key=_key('Resposta_24h'), height=82)
    with st.expander('🛡️ Carga, impacto e orientações', expanded=not (dados.get('Restricoes') or avaliacao.get('Restricoes') or {}).get('Carga')):
        restr = _restricoes(dados if 'Restricoes' in dados else avaliacao)
    payload['Restricoes'] = restr
    st.caption(f"🛡️ {restr['Carga']}　 ·　 Testes em carga {'autorizados' if restr['Testes_Carga'] else 'sem autorização'}　 ·　 Impacto {'autorizado' if restr['Impacto'] else 'sem autorização'}")
    lado = payload['Lado']
    campos = [('ADM', 'Dorsiflexão', '°', -30, 100, 'adm'), ('ADM', 'Flexão plantar', '°', 0, 100, 'adm'),
              ('Lunge', 'Joelho à parede', 'cm', 0, 40, 'lunge'), ('Edema', 'Figura de oito', 'cm', 0, 150, 'edema')]
    lados = ['Direito', 'Esquerdo']
    tem_outro = any(any(l != lado and v is not None for l, v in ((dados.get(k) or {}).get(m) or {}).items())
                    for k, m, *_ in campos)
    if lado in lados and not tem_outro:
        modo = _alternativas('🦶 Medidas da sessão', [f'Lado {lado.lower()}', 'Comparar os dois lados'], None, 'comparar')
        if modo != 'Comparar os dois lados':
            lados = [lado]
    else:
        st.markdown('**🦶 Medidas dos dois lados**')
    for grupo in ('ADM', 'Lunge', 'Edema'):
        payload[grupo] = {}
    colunas = st.columns(len(lados), gap='large')
    for l, coluna in zip(lados, colunas):
        with coluna:
            if len(lados) > 1:
                st.markdown('**🦶 ' + l + '**')
            for i, (grupo, nome, unidade, minimo, maximo, prefixo) in enumerate(campos):
                if i % 2 == 0:
                    par = st.columns(2)
                with par[i % 2]:
                    permitido = grupo != 'Lunge' or restr['Testes_Carga']
                    v = _num(f'{nome} ({unidade})', ((dados.get(grupo) or {}).get(nome) or {}).get(l),
                             f'{prefixo}:{nome}:{l}', minimo, maximo, .5, disabled=not permitido)
                    if v is not None and permitido:
                        payload[grupo].setdefault(nome, {})[l] = v
    if not restr['Testes_Carga']:
        st.caption('Joelho à parede indisponível sem autorização para testes em carga.')
    payload['Protocolo_Medidas'] = _text('📏 Condições das medidas e mudanças de protocolo', dados, 'Protocolo_Medidas')


def _gestos_sessao(dados, restricoes, anterior):
    from .acompanhamento import resumo_gesto
    secao('🏃 Relacional funcional', 'Marque a execução antes de registrar a dor. A quantidade e o apoio ajudam a comparar o mesmo movimento ao longo das sessões.')
    anteriores = dados.get('Gestos') or {}
    ativos = st.multiselect('Movimentos acompanhados', c.GESTOS, default=[g for g in anteriores if g in c.GESTOS], key=_key('gestos_alvo'))
    gestos = {}
    for nome in ativos:
        old = anteriores.get(nome) or {}
        permitido = c.gesto_permitido(nome, restricoes)
        opcoes = c.ESTADOS_TESTE if permitido else ['Não liberado', 'Não testado']
        col_estado, col_dor = st.columns([1, 1.25], gap='large')
        with col_estado:
            estado = _select('🏃 ' + nome, opcoes, old.get('Estado'), 'gesto:' + nome)
        with col_dor:
            dor = _escala('🔥 Dor · ' + nome, 'dor:' + nome, old.get('Dor'), bloqueado=estado != 'Realizado')
        item = {'Estado': estado, 'Condicoes': old.get('Condicoes', '')}
        previo = (anterior.get('Gestos') or {}).get(nome)
        if previo:
            st.caption(f"Anterior · {_data(anterior['Data'])} · {resumo_gesto(previo)}")
        if estado == 'Realizado':
            item['Dor'] = dor
            with st.expander('Quantidade, apoio e execução · ' + nome, expanded=not old.get('Capacidade')):
                a, b = st.columns(2)
                with a:
                    item['Capacidade'] = _num('Quantidade executada', old.get('Capacidade'), 'cap:' + nome)
                with b:
                    item['Unidade'] = _select('Unidade da quantidade', ['Repetições', 'Degraus', 'Metros', 'Minutos', 'Segundos'], old.get('Unidade'), 'unid:' + nome)
                item['Condicoes'] = st.text_input('Condições do teste, apoio e qualidade do movimento', value=old.get('Condicoes') or '', key=_key('cond:' + nome))
        elif not permitido:
            st.caption('Execução indisponível pelas restrições de carga ou impacto registradas.')
        elif estado == 'Incapaz de realizar' or old.get('Condicoes'):
            item['Condicoes'] = st.text_input('Observações · ' + nome, value=old.get('Condicoes') or '', key=_key('cond:' + nome))
        gestos[nome] = item
    if gestos:
        feitos = sum(item['Estado'] == 'Realizado' for item in gestos.values())
        tolerancia = c.percentual_formatado(c.tolerancia(gestos))
        st.html(f'<div class="pe-contexto"><strong>{feitos} de {len(gestos)} gestos realizados · Tolerância {tolerancia}</strong>'
                'Incapacidade recebe zero. Gestos sem teste, sem autorização ou sem nota de dor ficam fora da média.</div>')
    return gestos


def _percepcao_sessao(dados, avaliacao):
    from html import escape
    secao('🎯 Percepção de evolução e meta funcional')
    objetivo = avaliacao.get('Objetivo') or 'Objetivo não registrado'
    st.html(f'<div class="pe-contexto"><small>🏆 Objetivo do paciente · Avaliação de {_data(avaliacao["Data"])}</small>'
            f'<strong>{escape(objetivo)}</strong>Proximidade na avaliação · {_valor(avaliacao.get("Meta_Pct"), "%")}</div>')
    groc = _escala('📈 GROC · Como o paciente se sente desde o início do tratamento?', 'groc', dados.get('GROC'), -7, 7)
    st.caption('−7 · Piora máxima　　 0 · Sem mudança　　 +7 · Melhora máxima')
    a, b = st.columns(2, gap='large')
    with a:
        funcao = _escala('🦶 Função percebida em relação ao normal', 'funcao', dados.get('Percepcao_Funcao'), 0, 100, '%')
        confianca = _escala('💪 Confiança no tornozelo e pé (0–10)', 'confianca', dados.get('Confianca'))
    with b:
        meta = _escala('🎯 Proximidade da meta pessoal', 'meta', dados.get('Meta_Pct'), 0, 100, '%')
        satisfacao = _alternativas('🤝 PASS · Satisfeito se permanecesse como está hoje?', ['Não informado', 'Sim', 'Não'], dados.get('PASS'), 'pass')
    return dict(Percepcao_Funcao=funcao, Meta_Pct=meta, Confianca=confianca, GROC=groc, PASS=satisfacao)


def render_sessao(episodio=None):
    cabecalho('Check-in diário', 'Dor, mobilidade, tolerância e percepção de evolução.')
    episodio = episodio or tratamento_ativo()
    dados, escolha, data = _seletor_data('sessao')
    avaliacoes = _ler('avaliacao', episodio['_doc_id'])
    avaliacao = c.avaliacao_da_sessao(avaliacoes, {**dados, 'Data': data})
    if not avaliacao:
        st.warning('Registre uma avaliação com data igual ou anterior à sessão para iniciar o acompanhamento.')
        return
    referencia_key = 'tornozelo_referencia:' + st.session_state['tornozelo_editor_token']
    anterior = st.session_state.get(referencia_key)
    if anterior is not None and anterior != avaliacao['_doc_id']:
        for chave in list(st.session_state):
            if chave.startswith(_key('')):
                campo = chave[len(_key('')):]
                if campo in ('carga', 'testes_carga', 'impacto', 'Orientacoes', 'gestos_alvo') or campo.startswith(('gesto:', 'dor:', 'cap:', 'unid:', 'cond:')):
                    del st.session_state[chave]
        dados.pop('Restricoes', None)
        st.info('A data mudou a avaliação de referência. Confira as restrições e os gestos antes de salvar.')
    st.session_state[referencia_key] = avaliacao['_doc_id']
    sessoes = _ler('sessao', episodio['_doc_id'])
    anteriores = [r for r in sessoes if c.data_registro(r.get('Data')) < data and r['_doc_id'] != escolha]
    previa = max(anteriores, key=lambda r: (c.data_registro(r['Data']), r['_doc_id']), default={})
    st.caption(f"Avaliação de referência · {_data(avaliacao['Data'])}　 ·　 {episodio['Perfil']} · {episodio['Lado']}")
    payload = _base(episodio, data)
    payload['Avaliacao_ID'] = avaliacao['_doc_id']
    with st.container(border=True, key='ficha_sessao_sinais'):
        _sinais_sessao(dados, avaliacao, payload, previa)
    with st.container(border=True, key='ficha_sessao_gestos'):
        default = dados if escolha != 'novo' else {'Gestos': {k: {'Estado': 'Não testado'} for k in avaliacao.get('Gestos', {})}}
        payload['Gestos'] = _gestos_sessao(default, payload['Restricoes'], previa)
    with st.container(border=True, key='ficha_sessao_percepcao'):
        payload.update(_percepcao_sessao(dados, avaliacao))
        payload['Conduta'] = _text('📝 Intervenções, dosagem, intercorrências e plano', dados, 'Conduta', True)
    _salvamento('sessao', payload, avaliacao)


def _curva(frame, unidade, cores, limites=None):
    pontos = c.pontos_curva(frame.reset_index().to_dict('records'), list(frame.columns))
    if not pontos:
        st.caption('Sem medidas registradas neste intervalo.')
        return
    escala = alt.Scale(domain=list(limites)) if limites else alt.Scale(zero=False)
    series = list(frame.columns)
    legenda = alt.Legend(orient='bottom', title=None) if len(series) > 1 else None
    campos = alt.Chart(pd.DataFrame(pontos)).encode(
        x=alt.X('Sessão:N', sort=list(frame.index), scale=alt.Scale(domain=list(frame.index)),
                axis=alt.Axis(title=None, labelAngle=-35, labelOverlap=True)),
        y=alt.Y('Valor:Q', title=unidade, scale=escala),
        color=alt.Color('Medida:N', scale=alt.Scale(domain=series, range=cores), legend=legenda),
        detail='Trecho:N', order='Ordem:Q',
        tooltip=['Sessão:N', 'Medida:N', alt.Tooltip('Valor:Q', format='.3~g')]
    )
    linha = campos.mark_line(strokeWidth=3)
    pontos = campos.mark_point(size=68, filled=True, stroke='white', strokeWidth=1)
    if len(series) > 1:
        pontos = pontos.encode(shape=alt.Shape('Medida:N', legend=None))
        linha = linha.encode(strokeDash=alt.StrokeDash('Medida:N', legend=None))
    grafico = (linha + pontos).properties(height=208).configure_view(stroke=None)
    st.altair_chart(grafico, use_container_width=True)



def _valor(valor, sufixo=''):
    n = c.numero(valor)
    return 'Não medido' if n is None else f'{n:g}{sufixo}'


def render_painel(episodio=None):
    cabecalho('Painel analítico', 'Medidas e evolução até a sessão selecionada.')
    episodio = episodio or tratamento_ativo()
    sessoes = _ler('sessao', episodio['_doc_id'])
    avaliacoes = _ler('avaliacao', episodio['_doc_id'])
    if not sessoes:
        st.info('Registre um check-in para abrir os indicadores. A avaliação pode ser exportada na própria ficha.')
        return
    sessoes.sort(key=lambda r: (c.data_registro(r.get('Data')), r['_doc_id']), reverse=True)
    por_id = {s['_doc_id']: s for s in sessoes}
    if st.session_state.get('tornozelo_sessao_painel') not in por_id:
        st.session_state['tornozelo_sessao_painel'] = next(iter(por_id))
    rotulos = {ident: f"S{i} ({_data(por_id[ident]['Data'])[:5]})" for i, ident in enumerate(reversed(por_id), 1)}
    esquerda, direita = st.columns([3, 1.2])
    with esquerda:
        titulo('Indicadores da sessão')
    selecionado = direita.selectbox('Sessão em análise', list(por_id), format_func=rotulos.get, key='tornozelo_sessao_painel')
    historico = c.historico_ate(sessoes, selecionado)
    atual = historico[-1]
    avaliacao = c.avaliacao_da_sessao(avaliacoes, atual)
    if not avaliacao:
        st.warning('Não há avaliação disponível até esta data. Indicadores da sessão são exibidos sem presumir uma avaliação futura.')
    fonte = _data(avaliacao['Data']) if avaliacao else 'indisponível'
    st.caption(f"Sessão de {_data(atual['Data'])} · Força e testes da avaliação de {fonte}")
    lado = episodio['Lado']
    forca = (avaliacao.get('Dinamometria') or {}).get('Flexão plantar', {})
    lsi = c.simetria(forca.get('Direito'), forca.get('Esquerdo'), lado)
    adm = (atual.get('ADM') or {}).get('Dorsiflexão', {})
    bilateral = lado == 'Bilateral'
    mobilidade = ' / '.join(_valor(adm.get(l), '°') for l in c.LADOS[:2]) if bilateral else _valor(adm.get(lado), '°')
    if avaliacao:
        with st.expander(f'📋 Avaliação de referência · {fonte}'):
            st.write(avaliacao.get('QP') or 'Queixa não informada')
            st.write(avaliacao.get('HMA') or 'História não informada')
            st.write(avaliacao.get('Diagnostico') or 'Diagnóstico não informado')
            from .report import gerar_laudo
            st.download_button('Baixar avaliação (HTML para impressão em PDF)',
                               gerar_laudo(st.session_state.paciente, avaliacao, []),
                               file_name='Avaliacao_Tornozelo_GENUA.html', mime='text/html', on_click='ignore')
    k1, k2, k3, k4, k5, k6 = indicadores()
    k1.metric('Dor atual', _valor(atual.get('Dor'), '/10'))
    k2.metric('Pior dor em 24h', _valor(atual.get('Dor_24h'), '/10'))
    k3.metric('Dorsiflexão' + (' (D/E)' if bilateral else ''), mobilidade)
    k4.metric('Tolerância nos gestos', c.percentual_formatado(c.tolerancia(atual.get('Gestos'))))
    k5.metric('LSI · Flexão plantar', c.percentual_formatado(lsi) if lsi is not None else '—',
              help='Força da avaliação de referência. Requer lesão unilateral, dois lados medidos e referência maior que zero.')
    k6.metric('Função percebida', _valor(atual.get('Percepcao_Funcao'), '%'))
    objetivo_paciente(avaliacao.get('Objetivo'), c.tolerancia(atual.get('Gestos')),
                      c.numero(atual.get('Meta_Pct'), 0, 100), c.numero(atual.get('GROC'), -7, 7))
    abas = st.tabs(ABAS_PAINEL)
    with abas[0]:
        df = pd.DataFrame([{'Sessão': f"S{i+1} ({_data(r['Data'])[:5]})", 'Dor (0–10)': c.numero(r.get('Dor')), 'Função percebida (%)': c.numero(r.get('Percepcao_Funcao')), 'GROC (−7 a +7)': c.numero(r.get('GROC')), 'Tolerância (%)': c.tolerancia(r.get('Gestos'))} for i, r in enumerate(historico)]).set_index('Sessão')
        df['Pior dor em 24h'] = [c.numero(r.get('Dor_24h')) for r in historico]
        esquerda, direita = st.columns(2)
        with esquerda, st.container(border=True, key='ficha_curva_dor'):
            secao('🔥 Dor e reatividade em 24h')
            _curva(df[['Dor (0–10)', 'Pior dor em 24h']], 'Dor (0–10)',
                   [CORES_GENUA['alerta_erro'], CORES_GENUA['alerta_aviso']], (0, 10))
        with direita, st.container(border=True, key='ficha_curva_tolerancia'):
            secao('🏃 Tolerância nos gestos')
            st.caption('Média de (10 − dor) × 10. Incapaz recebe zero. Testes ausentes ou sem liberação ficam fora da média.')
            _curva(df[['Tolerância (%)']], 'Tolerância (%)', [CORES_GENUA['secundaria']], (0, 100))
        esquerda, direita = st.columns(2)
        with esquerda, st.container(border=True, key='ficha_curva_funcao'):
            secao('🎯 Função percebida')
            _curva(df[['Função percebida (%)']], 'Função (%)', [CORES_GENUA['primaria']], (0, 100))
        with direita, st.container(border=True, key='ficha_curva_groc'):
            secao('📈 Mudança percebida (GROC)')
            _curva(df[['GROC (−7 a +7)']], 'GROC', [CORES_GENUA['accent_ios']], (-7, 7))
        with st.expander('📋 Medidas por sessão'):
            st.dataframe(df, width='stretch')
        gestos = sorted({g for r in historico for g in r.get('Gestos', {})})
        if gestos:
            secao('🦶 Dor durante o movimento')
            gesto = st.selectbox('Movimento acompanhado', gestos, key='tornozelo_gesto_painel')
            registros = []
            for i, r in enumerate(historico):
                g = r.get('Gestos', {}).get(gesto, {})
                registros.append({'Sessão': f"S{i+1} ({_data(r['Data'])[:5]})", 'Estado': g.get('Estado', 'Não testado'), 'Dor': g.get('Dor') if g.get('Estado') == 'Realizado' else None, 'Quantidade': g.get('Capacidade'), 'Unidade': g.get('Unidade'), 'Condições': g.get('Condicoes', '')})
            _curva(pd.DataFrame(registros).set_index('Sessão')[['Dor']], 'Dor (0–10)', [CORES_GENUA['alerta_erro']], (0, 10))
            st.dataframe(pd.DataFrame(registros), hide_index=True, width='stretch')
    with abas[1], st.container(border=True, key="ficha_mobilidade_tornozelo"):
        from .report import relogios_adm
        secao('📐 Amplitude de movimento')
        # st.html remove os SVGs. O mesmo HTML autônomo do laudo mantém os arcos.
        import streamlit.components.v1 as components
        estilo = """<style>
            body{margin:0;font:15px/1.35 system-ui,sans-serif;color:#103e55}
            svg{display:block;margin:auto}p{color:#516872;margin:8px 0}
            .metric strong{font-size:17px}
            @media(max-width:520px){.metric{padding:8px!important}.metric strong{font-size:14px}}
        </style>"""
        components.html(estilo + relogios_adm(atual), height=294, scrolling=True)
        for grupo, medidas in [('ADM', c.MOVIMENTOS[:2]), ('Lunge', ['Joelho à parede']), ('Edema', ['Figura de oito'])]:
            for medida in medidas:
                secao('📐 ' + medida if grupo == 'ADM' else '📏 ' + medida)
                linhas = [{'Sessão': f"S{i+1} ({_data(r['Data'])[:5]})", **{lado: (r.get(grupo) or {}).get(medida, {}).get(lado) for lado in ['Direito', 'Esquerdo']}} for i, r in enumerate(historico)]
                _curva(pd.DataFrame(linhas).set_index('Sessão'), 'Graus (°)' if grupo == 'ADM' else 'Centímetros',
                       [CORES_GENUA['primaria'], CORES_GENUA['secundaria']])
        st.caption('Lacunas indicam medida ausente. Nenhuma medida anterior é copiada para uma sessão sem aferição.')
    with abas[1], st.container(border=True, key="ficha_forca_tornozelo"):
        secao("💪 Força bilateral e simetria")
        _mostrar_avaliacao(avaliacao)
    with abas[2]:
        from .analise_ui import render_analise
        render_analise(avaliacao, historico, episodio['Perfil'], avaliacoes)

    with st.container(border=True, key='ficha_laudo'):
        cabecalho_laudo()
        conclusao = st.text_area('Conclusão do fisioterapeuta', key='tornozelo_conclusao_' + selecionado)
        if st.button('Gerar laudo', type='primary', width='stretch', key='tornozelo_visualizar_' + selecionado):
            from .report import gerar_laudo
            html = gerar_laudo(st.session_state.paciente, avaliacao, historico, conclusao)
            st.download_button('Baixar laudo (HTML para impressão em PDF)', html, file_name='Laudo_Tornozelo_GENUA.html',
                               mime='text/html', key='tornozelo_download_' + selecionado, on_click='ignore', width='stretch')
            components.html(html, height=1100, scrolling=True)


def _mostrar_avaliacao(avaliacao):
    if not avaliacao:
        return
    st.caption('Medidas da avaliação de ' + avaliacao['Data'] + '; não são medidas novas do check-in.')
    linhas = []
    for movimento, valores in (avaliacao.get('Dinamometria') or {}).items():
        linhas.append({'Movimento': movimento, 'Direito': valores.get('Direito'), 'Esquerdo': valores.get('Esquerdo'), 'Unidade': avaliacao.get('Dinamometria_Unidade'), 'LSI (%)': c.simetria(valores.get('Direito'), valores.get('Esquerdo'), avaliacao.get('Lado'))})
    if linhas:
        st.dataframe(pd.DataFrame(linhas), hide_index=True, width='stretch')
        forca = pd.DataFrame(linhas).melt(id_vars=['Movimento', 'Unidade'], value_vars=['Direito', 'Esquerdo'],
                                         var_name='Lado', value_name='Força').dropna(subset=['Força'])
        if not forca.empty:
            grafico = alt.Chart(forca).mark_bar(cornerRadiusEnd=3).encode(
                y=alt.Y('Movimento:N', title=None, sort=list(c.MOVIMENTOS)),
                yOffset='Lado:N', x=alt.X('Força:Q', title='Força (' + str(avaliacao.get('Dinamometria_Unidade') or 'unidade não informada') + ')'),
                color=alt.Color('Lado:N', scale=alt.Scale(domain=['Direito', 'Esquerdo'],
                    range=[CORES_GENUA['primaria'], CORES_GENUA['secundaria']]), legend=alt.Legend(orient='bottom')),
                tooltip=['Movimento:N', 'Lado:N', 'Força:Q', 'Unidade:N'])
            st.altair_chart(grafico.properties(height=240), use_container_width=True)
        st.caption('LSI = acometido ÷ referência × 100. Não calculado para lesão bilateral ou referência ausente/zero. Simetria não comprova força suficiente.')
    for grupo in ['Resistencia', 'Equilibrio', 'Saltos', 'Perimetria', 'Testes_Especiais', 'Questionarios']:
        valores = avaliacao.get(grupo) or {}
        if valores:
            with st.expander({'Resistencia': 'Resistência', 'Equilibrio': 'Equilíbrio', 'Testes_Especiais': 'Testes especiais', 'Questionarios': 'Questionários'}.get(grupo, grupo)):
                st.dataframe(pd.DataFrame.from_dict(valores, orient='index'), width='stretch')
