"""GENUA | Tela de Cadastro, Edição e Seleção de Paciente (Estilo Apple HIG)."""
from modules.tornozelo import clinical as c
from modules.tornozelo.repository import listar, salvar
from services.anamnese import pistas, sugerir_regiao, sugerir_lado, sugerir_perfil
from services.regions import REGIOES
from services.patient_context import limpar_contexto_paciente, preparar_contexto_paciente
import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
from datetime import datetime, date
from config import cabecalho, ficha_paciente, secao, toast
from firebase_client import db, conn, invalidar_cache


def _ativar_wake_lock_mobile():
    """Mantém a tela do celular ativa (Wake Lock API) e envia heartbeat para não cair a sessão."""
    components.html(
        """
        <script>
        (function() {
            async function manterTelaViva() {
                try {
                    if ('wakeLock' in navigator) {
                        await navigator.wakeLock.request('screen');
                    }
                } catch (e) {}
            }
            manterTelaViva();
            document.addEventListener('visibilitychange', () => {
                if (document.visibilityState === 'visible') manterTelaViva();
            });
        })();
        </script>
        """,
        height=0,
        width=0,
    )


def _calcular_idade_exata(dt_nasc: date) -> int:
    """Calcula a idade exata em anos considerando anos bissextos (mês e dia)."""
    hoje = datetime.now().date()
    return hoje.year - dt_nasc.year - ((hoje.month, hoje.day) < (dt_nasc.month, dt_nasc.day))


def _parse_data_nasc(data_str: str) -> date:
    """Converte string DD/MM/YYYY ou YYYY-MM-DD em objeto date seguro."""
    if not data_str:
        return date(2000, 1, 1)
    s = str(data_str).strip()[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            pass
    return date(2000, 1, 1)


def _limpar_contexto_paciente_anterior():
    limpar_contexto_paciente(st.session_state)


def _abrir_ficha(paciente, regiao, modulo, episodio=None, anamnese=None):
    _limpar_contexto_paciente_anterior()
    st.session_state.update(paciente=paciente, membro_ativo=regiao, pagina="painel_clinico",
                            modulo_ativo=modulo)
    preparar_contexto_paciente(st.session_state)
    if episodio:
        st.session_state['tornozelo_abrir_episodio'] = episodio
        st.query_params['ep'] = episodio
    else:
        st.query_params.pop('ep', None)
    if modulo == 'Check-in Diário 📝' and regiao == c.REGIAO:
        st.session_state['novo_checkin_episodio'] = episodio
    if regiao == 'Joelho' and modulo == 'Avaliação Inicial 🔎' and not anamnese:
        st.session_state['retomar_avaliacao'] = True
    if anamnese:
        st.session_state['anamnese_joelho'] = anamnese


def _continuar_tratamento(paciente):
    try:
        joelho = conn.read_paciente('Avaliacao_Inicial', paciente)
        tem_joelho = not joelho.empty or not conn.read_paciente('Evolucao', paciente).empty
        episodios = listar(conn, 'episodio', paciente)
        avaliacoes = listar(conn, 'avaliacao', paciente) if episodios else []
    except Exception:
        st.warning('Não foi possível consultar os tratamentos deste paciente. Recarregue para tentar novamente.')
        return None
    opcoes = {}
    if tem_joelho:
        opcoes['joelho'] = ('🦵 Joelho', 'Joelho', None, True)
    avaliados = {a['Episodio_ID'] for a in avaliacoes if c.data_registro(a.get('Data')) <= date.today()}
    for ep in sorted(episodios, key=lambda r: c.data_registro(r.get('Data')), reverse=True):
        ident = ep['_doc_id']
        data = c.data_registro(ep['Data']).strftime('%d/%m/%Y')
        opcoes[ident] = (f"🦶 Tornozelo e pé · {ep['Lado']} · {ep['Perfil']} · {data} · {ep['Titulo'][:45]}",
                         c.REGIAO, ident, ident in avaliados)
    if not opcoes:
        return False
    with st.container(border=True, key='ficha_continuar'):
        secao('Continuar tratamento')
        if len(opcoes) > 1:
            ident = st.selectbox('Tratamento em andamento', list(opcoes), format_func=lambda k: opcoes[k][0],
                                 key='continuar:' + paciente)
        else:
            ident = next(iter(opcoes))
            if ident == 'joelho':
                st.write('🦵 Joelho')
            else:
                ep = next(item for item in episodios if item['_doc_id'] == ident)
                st.write(f"🦶 Tornozelo e pé · {ep['Lado']} · {ep['Perfil']}")
        _, regiao, episodio, pronto = opcoes[ident]
        if pronto:
            c_acao1, c_acao2 = st.columns([1.4, 1])
            c_acao1.button('📝 Ir para o check-in', type='primary', width='stretch',
                           on_click=_abrir_ficha, args=(paciente, regiao, 'Check-in Diário 📝', episodio))
            c_acao2.button('📊 Abrir painel', width='stretch',
                           on_click=_abrir_ficha, args=(paciente, regiao, 'Painel Analítico 📊', episodio))
        st.button('🔎 Abrir avaliação' if pronto else '🔎 Completar avaliação',
                  type='secondary' if pronto else 'primary', width='stretch',
                  on_click=_abrir_ficha, args=(paciente, regiao, 'Avaliação Inicial 🔎', episodio))
    return True


def _nova_anamnese(paciente, diagnostico):
    with st.container(border=True, key='ficha_anamnese_comum'):
        secao('📋 Anamnese inicial', 'Descreva a queixa deste atendimento para escolher a ficha de avaliação.')
        prefixo = 'entrada:' + paciente + ':'
        salvo = st.session_state.get('rascunhos_entrada', {}).get(paciente, {})
        qp = st.text_input('Queixa principal', value=salvo.get('qp', ''), key=prefixo + 'qp').strip()
        hma = st.text_area('História e mecanismo da lesão', value=salvo.get('hma', ''), key=prefixo + 'hma').strip()
        a, b = st.columns(2)
        objetivo = a.text_input('Qual atividade o paciente quer retomar?', value=salvo.get('objetivo', ''), key=prefixo + 'objetivo').strip()
        dx = b.text_input('Diagnóstico de encaminhamento deste atendimento', value=salvo.get('dx', diagnostico),
                          key=prefixo + 'dx').strip()
        if not (qp or hma or dx):
            return
        achados = pistas(qp, hma, dx)
        sugestao = sugerir_regiao(qp, hma, dx)
        if sugestao:
            st.success(f"Ficha sugerida · {sugestao}  —  Com base em {', '.join(achados[sugestao])}.")
        elif len(achados) > 1:
            st.warning('Há mais de uma região no relato. Confirme qual será avaliada agora.')
        elif achados:
            st.info(f"{next(iter(achados))} ainda não tem ficha específica. Você pode guardar a anamnese nesta tela ou corrigir a região.")
        else:
            st.caption('A região ainda não está clara. Escolha a ficha ou complete o relato.')
        if not sugestao:
            if st.button('Guardar rascunho nesta sessão', key=prefixo + 'guardar'):
                st.session_state.setdefault('rascunhos_entrada', {})[paciente] = dict(qp=qp, hma=hma, objetivo=objetivo, dx=dx)
                st.success('Rascunho disponível enquanto você estiver na lista de pacientes. Não foi gravado no prontuário.')
        regioes = list(REGIOES)
        regiao = st.radio('Ficha a abrir', regioes, index=regioes.index(sugestao) if sugestao else None,
                          horizontal=True, key=prefixo + 'regiao:' + (sugestao or '|'.join(sorted(achados)) or 'manual'))
        if not regiao:
            return
        perfil = None
        lados = c.LADOS if regiao == c.REGIAO else ['Direito', 'Esquerdo', 'Bilateral (Dir > Esq)', 'Bilateral (Esq > Dir)', 'Bilateral (Simétrico)']
        pista_lado = sugerir_lado(qp, hma, dx) if regiao == sugestao else None
        col = st.columns(2) if regiao == c.REGIAO else [st]
        lado = col[0].selectbox('Lado do tratamento', lados, index=lados.index(pista_lado) if pista_lado else None,
                                key=f'{prefixo}lado:{regiao}:{pista_lado}')
        if regiao == c.REGIAO:
            condicao = sugerir_perfil(qp, hma, dx) if regiao == sugestao else None
            perfil = col[1].selectbox('Condição principal', c.PERFIS, index=c.PERFIS.index(condicao) if condicao else None,
                                      key=f'{prefixo}perfil:{condicao}')
        if not qp:
            st.caption('Preencha a queixa principal para abrir a ficha.')
        st.button(f'Confirmar e abrir avaliação de {regiao.lower()}', type='primary', width='stretch',
                  disabled=not qp or not lado or (regiao == c.REGIAO and not perfil),
                  on_click=_confirmar_entrada,
                  args=(paciente, prefixo, regiao, lado, perfil, (qp, hma, dx)))


def _confirmar_entrada(paciente, prefixo, regiao, lado, perfil, relato):
    # O último campo pode ter mudado no mesmo clique que confirma a sugestão.
    qp, hma, dx = (st.session_state[prefixo + campo].strip() for campo in ('qp', 'hma', 'dx'))
    if not qp or (qp, hma, dx) != relato:
        st.info('O relato mudou. Confira a sugestão atualizada antes de confirmar.')
        return
    objetivo = st.session_state[prefixo + 'objetivo'].strip()
    campos = dict(QP=qp, HMA=hma, Diagnostico=dx)
    if regiao == 'Joelho':
        campos.update(Objetivo_Paciente=objetivo, Lado_Acometido=lado)
        _abrir_ficha(paciente, regiao, 'Avaliação Inicial 🔎', anamnese=campos)
        return
    campos['Objetivo'] = objetivo
    # Manter a identidade do episódio em caso de repetição da gravação.
    estado = st.session_state.setdefault(prefixo + 'gravacao', dict(
        paciente=paciente, membro_ativo=regiao, user_email=st.session_state.get('user_email')))
    payload = dict(Paciente=paciente, Membro=regiao, Titulo=qp, Data=date.today().isoformat(),
                   Lado=lado, Perfil=perfil, Anamnese_Inicial=campos)
    try:
        episodio = salvar(db, estado, 'episodio', payload)
        invalidar_cache(c.COLECOES['episodio'], paciente)
    except Exception as exc:
        st.error(f'Não foi possível iniciar o tratamento: {exc}')
        return
    _abrir_ficha(paciente, regiao, 'Avaliação Inicial 🔎', episodio)


def render():
    _ativar_wake_lock_mobile()

    if not (st.session_state.get('busca_cadastro') or st.session_state.get('abrir_cadastro') or st.session_state.get('novo_cadastro')):
        cabecalho("GENUA", "Avaliação e acompanhamento musculoesquelético")

    # 1. LEITURA OTIMIZADA COM CACHE (via firebase_client) + FALLBACK SEGURO
    df_cad = pd.DataFrame()
    lista_nomes = []
    try:
        df_cad = conn.read("Cadastro")
        if not df_cad.empty and "Nome" in df_cad.columns:
            lista_nomes = sorted(
                list(set(df_cad["Nome"].dropna().astype(str).str.strip().tolist()))
            )
            lista_nomes = [n for n in lista_nomes if n]
    except Exception:
        try:
            docs = db.collection("Cadastro").stream()
            lista_nomes = sorted(
                list(set([doc.to_dict().get("Nome", "").strip() for doc in docs if doc.to_dict().get("Nome")]))
            )
        except Exception as e:
            st.warning(f"⚠️ Não foi possível carregar a lista de pacientes: {e}")

    alvo = st.session_state.pop("abrir_cadastro", None)
    if alvo in lista_nomes:
        st.session_state.update(busca_cadastro=alvo, novo_cadastro=False)

    def novo():
        st.session_state.update(busca_cadastro=None, novo_cadastro=True)

    def selecionar():
        st.session_state['novo_cadastro'] = False

    with st.container(border=True, key="ficha_busca"):
        c_sel, c_novo = st.columns([3, 1], vertical_alignment="bottom")
        paciente = c_sel.selectbox("Buscar paciente", lista_nomes, index=None,
                                   placeholder="Digite o nome do paciente", key="busca_cadastro",
                                   on_change=selecionar)
        c_novo.button("Novo paciente", icon=":material/person_add:", on_click=novo, type="primary", width="stretch")

    if not paciente and lista_nomes and not st.session_state.get('novo_cadastro'):
        with st.container(border=True, key='ficha_lista'):
            secao('Pacientes', 'Selecione um prontuário para continuar o atendimento.')
            pagina = 0
            if len(lista_nomes) > 8:
                pagina = st.selectbox('Página', range((len(lista_nomes)+7)//8),
                                      format_func=lambda i: f'{i*8+1} a {min(i*8+8, len(lista_nomes))} de {len(lista_nomes)}')
            for i, nome in enumerate(lista_nomes[pagina*8:pagina*8+8]):
                if st.button(nome, icon=':material/account_circle:', key=f'abrir_nome_{i}', width='stretch'):
                    st.session_state['abrir_cadastro'] = nome
                    st.rerun()
        return

    # Limite de 100 anos exatos conforme solicitado
    data_minima_100_anos = date(datetime.now().year - 100, 1, 1)

    # 3. MODO A: CADASTRO DE NOVO PACIENTE
    if not paciente:
        with st.container(border=True, key="ficha_cadastro"):
            secao(
                "Identificação",
                "Preencha os dados basais, indicação e a hipótese diagnóstica de encaminhamento."
            )

            nome = st.text_input("Nome Completo *", placeholder="Ex: Gabriel Medina")

            c_cad1, c_cad2, c_cad3 = st.columns(3)
            with c_cad1:
                data_padrao = date(2000, 1, 1)
                dt_nasc = st.date_input(
                    "Data de Nascimento *",
                    value=data_padrao,
                    min_value=data_minima_100_anos,
                    max_value=datetime.today().date(),
                    format="DD/MM/YYYY"
                )
            with c_cad2:
                cpf = st.text_input("CPF", placeholder="000.000.000-00")
            with c_cad3:
                telefone = st.text_input("Telefone (WhatsApp)", placeholder="(11) 99999-9999")

            c_cad4, c_cad5 = st.columns(2)
            with c_cad4:
                email = st.text_input("E-mail", placeholder="paciente@email.com")
            with c_cad5:
                ocupacao = st.text_input("Atividade Ocupacional / Esporte", placeholder="Ex: Atleta Amador / Engenheiro")

            st.markdown("<hr style='margin: 20px 0;'>", unsafe_allow_html=True)

            secao(
                "Diagnóstico e indicação",
                "Registre o diagnóstico de encaminhamento e quem indicou o atendimento."
            )
            c_dx1, c_dx2 = st.columns([1.8, 1.2])
            with c_dx1:
                dx_clinico = st.text_input(
                    "Diagnóstico Clínico / Médico",
                    placeholder="Ex.: reconstrução de LCA, entorse lateral do tornozelo..."
                )
            with c_dx2:
                medico_indicador = st.text_input(
                    "🤝 Indicação",
                    placeholder="Ex: Dr. Felipe / Paciente João / Instagram / Demanda Espontânea"
                )

            st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

            if st.button("Salvar cadastro e iniciar anamnese", width="stretch", type="primary"):
                nome_limpo = nome.strip()
                if nome_limpo == "":
                    st.error("⚠️ O Nome Completo é obrigatório para abrir o prontuário.")
                elif any(n.lower() == nome_limpo.lower() for n in lista_nomes):
                    st.warning(f"⚠️ Já existe um paciente cadastrado como **{nome_limpo}**. Selecione-o na barra de busca acima para abrir ou editar seu prontuário.")
                else:
                    with st.spinner("Salvando cadastro…"):
                        try:
                            idade_calc = _calcular_idade_exata(dt_nasc)
                            novo_cad = {
                                "Nome": nome_limpo,
                                "Data_Nascimento": dt_nasc.strftime("%d/%m/%Y"),
                                "Idade": idade_calc,
                                "CPF": cpf.strip(),
                                "Telefone": telefone.strip(),
                                "Email": email.strip(),
                                "Cidade_Estado": "",
                                "Ocupacao": ocupacao.strip(),
                                "Diagnostico_Clinico": dx_clinico.strip(),
                                "Medico_Indicador": medico_indicador.strip(),
                                "Historia": "",
                            }

                            db.collection("Cadastro").add(novo_cad)
                            invalidar_cache("Cadastro")

                            st.session_state["abrir_cadastro"] = nome_limpo
                            st.rerun()

                        except Exception as e:
                            st.error(f"❌ Falha crítica reportada pelo servidor: {e}")

    # 4. MODO B: PACIENTE EXISTENTE SELECIONADO (Card de Resumo + Edição Rápida de Cadastro)
    else:
        dados_pac = {}
        if not df_cad.empty and "Nome" in df_cad.columns:
            filtro = df_cad[df_cad["Nome"].astype(str).str.strip() == paciente]
            if not filtro.empty:
                dados_pac = filtro.iloc[-1].dropna().to_dict()

        # Recalcula a idade dinamicamente se houver Data_Nascimento válida
        dt_nasc_salva = dados_pac.get("Data_Nascimento")
        if dt_nasc_salva and str(dt_nasc_salva).strip():
            dt_parsed = max(_parse_data_nasc(str(dt_nasc_salva)), data_minima_100_anos)
            idade_exib = _calcular_idade_exata(dt_parsed)
        else:
            dt_parsed = date(2000, 1, 1)
            idade_exib = dados_pac.get("Idade", "—")

        with st.container(border=True, key="ficha_perfil"):
            ficha_paciente(paciente, f'{int(idade_exib)} anos' if pd.notna(idade_exib) and isinstance(idade_exib, (int, float)) else 'Cadastro do paciente')
            with st.expander("Dados cadastrais e indicação"):
                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    ed_dt_nasc = st.date_input(
                        "Data de Nascimento",
                        value=dt_parsed,
                        min_value=data_minima_100_anos,
                        max_value=datetime.today().date(),
                        format="DD/MM/YYYY",
                        key=f"{paciente}:ed_dt_nasc"
                    )
                with ec2:
                    ed_tel = st.text_input("Telefone (WhatsApp)", value=str(dados_pac.get("Telefone", "") or ""), key=f"{paciente}:ed_tel")
                with ec3:
                    ed_ocup = st.text_input("Ocupação / Esporte", value=str(dados_pac.get("Ocupacao", "") or ""), key=f"{paciente}:ed_ocup")

                ec4, ec5 = st.columns([1.8, 1.2])
                with ec4:
                    ed_dx = st.text_input("Diagnóstico Clínico / Médico", value=str(dados_pac.get("Diagnostico_Clinico", "") or ""), key=f"{paciente}:ed_dx")
                with ec5:
                    ed_med = st.text_input("🤝 Indicação", value=str(dados_pac.get("Medico_Indicador", "") or ""), key=f"{paciente}:ed_med")

                if st.button("💾 Atualizar Cadastro", type="secondary", key=f"{paciente}:btn_salvar_ed_cad"):
                    with st.spinner("Atualizando cadastro…"):
                        try:
                            idade_nova = _calcular_idade_exata(ed_dt_nasc)
                            campos_atualizados = {
                                "Data_Nascimento": ed_dt_nasc.strftime("%d/%m/%Y"),
                                "Idade": idade_nova,
                                "Telefone": ed_tel.strip(),
                                "Ocupacao": ed_ocup.strip(),
                                "Diagnostico_Clinico": ed_dx.strip(),
                                "Medico_Indicador": ed_med.strip(),
                            }
                            docs_pac = list(db.collection("Cadastro").where("Nome", "==", paciente).stream())
                            if docs_pac:
                                for d_ref in docs_pac:
                                    db.collection("Cadastro").document(d_ref.id).update(campos_atualizados)
                            else:
                                campos_atualizados["Nome"] = paciente
                                db.collection("Cadastro").add(campos_atualizados)

                            invalidar_cache("Cadastro")
                            toast("Dados cadastrais atualizados com sucesso!", "success")
                            st.rerun()
                        except Exception as e:
                            toast(f"Erro ao atualizar cadastro: {e}", "error")

        ativo = _continuar_tratamento(paciente)
        if ativo is None:
            return
        if ativo and not st.toggle("Iniciar novo tratamento", key="iniciar:" + paciente):
            return
        # O diagnóstico cadastral pode ser de outro episódio.
        dx = '' if ativo else dados_pac.get('Diagnostico_Clinico')
        _nova_anamnese(paciente, dx if isinstance(dx, str) else '')
