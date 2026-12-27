"""
GENUA | Inteligência Clínica
Entrypoint: orquestra roteamento e Top Navigation Bar estilo Apple (Sem Sidebar).
"""
from services.patient_context import limpar_contexto_paciente, preparar_contexto_paciente
import streamlit as st

# 1) Configuração visual (set_page_config DEVE ser o 1º comando Streamlit)
from config import aplicar_tema, ficha_paciente, MODULOS
from streamlit.errors import StreamlitSecretNotFoundError
import socket

aplicar_tema()

try:
    emulador_ativo = st.secrets.get("GENUA_EMULADOR", False)
except StreamlitSecretNotFoundError:
    emulador_ativo = False

if emulador_ativo:
    st.html('<div class="genua-ambiente">Emulador local · Dados fictícios</div>')
    try:
        with socket.create_connection(("127.0.0.1", 8080), timeout=1):
            pass
    except OSError:
        st.error("O emulador do Firestore está desligado. Inicie o emulador e recarregue a página.")
        st.stop()

from routing import aplicar_roteamento
paciente_alvo, menu_forcado = aplicar_roteamento()

# ============================================================
# Helper de Isolamento de Sessão entre Pacientes (Anti-State Bleed)
# ============================================================
def _limpar_estado_paciente_ativo():
    """Descarta todo o estado clínico anterior e preserva autenticação/navegação."""
    limpar_contexto_paciente(st.session_state)


# ============================================================
# Despacho de telas
# ============================================================
if st.session_state.pagina == 'login':
    import ui_login

    ui_login.render()

elif st.session_state.pagina == 'dados_paciente':
    import ui_dados_paciente

    ui_dados_paciente.render()

elif st.session_state.pagina == 'painel_clinico':
    from services.regions import destino
    import importlib

    # Guard-rail: se cair em painel_clinico sem paciente definido, redireciona com segurança
    if not st.session_state.get('paciente'):
        st.session_state.pagina = 'dados_paciente'
        st.rerun()

    # Prepare before mounting navigation widgets: region/patient changes must
    # not erase widgets that have already been rendered in this run.
    preparar_contexto_paciente(st.session_state)
    paciente_alvo = st.session_state.get('paciente_alvo', False)
    if st.session_state.get('modulo_ativo') not in MODULOS:
        st.session_state.modulo_ativo = next(iter(MODULOS))
    menu = 'Painel Analítico 📊' if paciente_alvo else st.session_state.modulo_ativo
    modulo_nome, funcao = destino(st.session_state.get('membro_ativo'), menu)
    modulo = importlib.import_module(modulo_nome)

    def voltar():
        nome = st.session_state.paciente
        _limpar_estado_paciente_ativo()
        st.session_state.update(pagina='dados_paciente', paciente=None, abrir_cadastro=nome)

    def navegar(aba):
        st.session_state.modulo_ativo = aba
        if aba == 'Avaliação Inicial 🔎' and st.session_state.get('membro_ativo') == 'Joelho':
            st.session_state['retomar_avaliacao'] = True
        if aba == 'Check-in Diário 📝' and st.session_state.get('tornozelo_episodio'):
            st.session_state['novo_checkin_episodio'] = st.session_state.tornozelo_episodio

    # A região vem do tratamento confirmado. Trocas passam pela lista de tratamentos.
    contexto = {}
    if not paciente_alvo:
        barra = st.container(key='navegacao_prontuario', border=True)
        identidade = barra.container()
        with barra.container(key='menu_clinico'):
            for coluna, (aba, nome) in zip(st.columns(3), MODULOS.items()):
                coluna.button(nome, key='modulo_' + aba, on_click=navegar, args=(aba,),
                              type='primary' if menu == aba else 'secondary', width='stretch',
                              disabled=menu == aba)
        with identidade:
            perfil, sair = st.columns([4, 1.3], vertical_alignment='center')
            sair.button('Pacientes', icon=':material/arrow_back:', on_click=voltar, width='stretch')
    detalhe = '🦵 Joelho'
    if hasattr(modulo, 'tratamento_ativo'):
        episodio = modulo.tratamento_ativo()
        contexto['episodio'] = episodio
        detalhe = f"🦶 Tornozelo e pé · {episodio['Lado']} · {episodio['Perfil']}"
    if not paciente_alvo:
        with perfil:
            ficha_paciente(st.session_state.paciente, detalhe)
    getattr(modulo, funcao)(**contexto)

# ============================================================
# Fail-safe: proteção global contra tela branca
# ============================================================
paginas_validas = ['login', 'dados_paciente', 'painel_clinico']
if st.session_state.get('pagina') not in paginas_validas:
    st.session_state.pagina = 'dados_paciente'
    st.rerun()
