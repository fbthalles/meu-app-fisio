"""GENUA | Conexão Firebase/Firestore e adapter de leitura.

Performance: leituras passam por @st.cache_data com TTL de 60s.
Após qualquer escrita, o cache da coleção afetada é invalidado.
"""
import os
import re
import json
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError
import pandas as pd
import firebase_admin
from firebase_admin import credentials, firestore

# ============================================================
# INICIALIZAÇÃO DO FIREBASE (com autocura de credenciais)
# ============================================================
def _cliente_firebase():
    if firebase_admin._apps:
        return firestore.client()

    try:
        raw_text = st.secrets["FIREBASE_JSON"]
    except (StreamlitSecretNotFoundError, KeyError):
        st.warning("Para acessar os dados clínicos, configure FIREBASE_JSON em .streamlit/secrets.toml e recarregue o GENUA.")
        st.stop()

    try:
        cred_dict = json.loads(raw_text)
    except json.JSONDecodeError:
        # Autocura: se houver quebras de linha corrompidas no Secrets,
        # reconstrói o dicionário nativamente.
        proj_id_match = re.search(r'"project_id":\s*"([^"]+)"', raw_text)
        email_match = re.search(r'"client_email":\s*"([^"]+)"', raw_text)
        pk_match = re.search(r'"private_key":\s*"(.*?)"', raw_text, re.DOTALL)

        if proj_id_match and email_match and pk_match:
            pk_content = pk_match.group(1).replace("\\n", "\n")
            while "\n\n" in pk_content:
                pk_content = pk_content.replace("\n\n", "\n")
            cred_dict = {
                "type": "service_account",
                "project_id": proj_id_match.group(1),
                "private_key": pk_content.strip(),
                "client_email": email_match.group(1),
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        else:
            st.error("❌ Erro crítico: As credenciais do Firebase contidas no Secrets estão ilegíveis.")
            st.stop()

    cred = credentials.Certificate(cred_dict)
    firebase_admin.initialize_app(cred)

    return firestore.client()


try:
    emulador_ativo = st.secrets.get("GENUA_EMULADOR", False)
except StreamlitSecretNotFoundError:
    emulador_ativo = False

if emulador_ativo:
    from google.auth.credentials import AnonymousCredentials
    from google.cloud.firestore import Client

    os.environ["FIRESTORE_EMULATOR_HOST"] = "127.0.0.1:8080"
    db = Client(project="demo-genua", credentials=AnonymousCredentials())
else:
    db = _cliente_firebase()


_pacientes_em_cache: dict[str, set[str]] = {}


# ============================================================
# LEITURA COM CACHE (TTL 60s) — reduz drasticamente travamentos
# ============================================================
@st.cache_data(ttl=60, show_spinner=False)
def _ler_colecao_cached(worksheet: str) -> pd.DataFrame:
    """Lê uma coleção inteira do Firestore. Cache de 60s por coleção."""
    docs = db.collection(worksheet).stream()
    dados = [d.to_dict() for d in docs]
    return pd.DataFrame(dados) if dados else pd.DataFrame()


@st.cache_data(ttl=60, show_spinner=False)
def _ler_paciente_cached(worksheet: str, paciente: str) -> pd.DataFrame:
    """Lê documentos de uma coleção filtrados por paciente. Cache de 60s."""
    _pacientes_em_cache.setdefault(worksheet, set()).add(paciente)
    docs = db.collection(worksheet).where("Paciente", "==", paciente).stream()
    dados = [{**d.to_dict(), "_doc_id": d.id, "_versao": d.update_time.rfc3339()} for d in docs]
    return pd.DataFrame(dados) if dados else pd.DataFrame()


def invalidar_cache(worksheet: str = None, paciente: str = None):
    """Limpa o cache de forma granular por coleção e (quando informado) por paciente.

    - worksheet=None: limpa todos os caches.
    - worksheet informado + paciente informado: limpa apenas a coleção e aquele paciente.
    - worksheet informado + paciente=None: limpa a coleção e todos os pacientes cacheados nela.
    """
    if worksheet is None:
        _ler_colecao_cached.clear()
        _ler_paciente_cached.clear()
        _pacientes_em_cache.clear()
        return

    _ler_colecao_cached.clear(worksheet)
    if paciente:
        _ler_paciente_cached.clear(worksheet, paciente)
        if worksheet in _pacientes_em_cache:
            _pacientes_em_cache[worksheet].discard(paciente)
    else:
        for pac in list(_pacientes_em_cache.pop(worksheet, ())):
            _ler_paciente_cached.clear(worksheet, pac)


# ============================================================
# ADAPTER DE COMPATIBILIDADE (mantém API antiga conn.read/conn.update)
# ============================================================
class FirebaseAdapter:
    def read(self, worksheet: str = "Evolucao", ttl: int = 0) -> pd.DataFrame:
        """Lê coleção. O parâmetro ttl é mantido por compatibilidade
        mas o cache real é controlado pelo decorator (60s)."""
        return _ler_colecao_cached(worksheet)

    def read_paciente(self, worksheet: str, paciente: str) -> pd.DataFrame:
        """Lê só os documentos de um paciente (mais rápido que filtrar depois)."""
        return _ler_paciente_cached(worksheet, paciente)

    def update(self, worksheet: str = "Evolucao", data: pd.DataFrame = None):
        """Insere o último registro do DataFrame e invalida o cache."""
        novo_registro = data.iloc[-1].dropna().to_dict()
        colecao = db.collection(worksheet)
        doc_id = novo_registro.pop("_doc_id", None) or novo_registro.get("Sessao_ID")
        if doc_id:
            colecao.document(doc_id).set(novo_registro, merge=True)
        else:
            colecao.add(novo_registro)
        invalidar_cache(worksheet, novo_registro.get("Paciente"))


conn = FirebaseAdapter()
