"""Executar com streamlit run scripts/preview_tornozelo.py. Banco exclusivamente local."""
import json
import os
import sys
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import streamlit as st
from scripts.ankle_preview_store import PreviewDB, PreviewConnection
from config import aplicar_tema

aplicar_tema()
fixture = json.loads((ROOT / 'fixtures/tornozelo_lucas_12_sessoes.json').read_text())
# A verificação de interface usa uma cópia descartável, sem tocar na prévia habitual.
qa = os.environ.get('GENUA_PREVIA_QA') == '1'
local_db = PreviewDB(ROOT / '.local' / ('genua_qa.sqlite3' if qa else 'genua_ankle_preview.sqlite3'))
casos = ROOT / '.emulator/casos.json'
if qa and casos.exists():
    joelho = [r for r in json.loads(casos.read_text()) if r.get('Paciente') == 'Maria Lua']
    if joelho:
        local_db.seed([{'collection': 'Cadastro', 'id': 'demo-maria', 'data': {'Nome': 'Maria Lua'}}])
        local_db.seed([{'collection': 'Avaliacao_Inicial' if 'Data_Avaliacao' in r else 'Evolucao',
                        'id': f'demo-maria-{i:02d}', 'data': r} for i, r in enumerate(joelho)])
local_db.seed(fixture['records'])
local_conn = PreviewConnection(local_db)
# This entrypoint is a separate Streamlit process; real firebase_client is never imported.
fake = ModuleType('firebase_client')
fake.db, fake.conn, fake.invalidar_cache = local_db, local_conn, lambda *args: None
sys.modules['firebase_client'] = fake
# Also refresh bindings if an older preview was already open in this process.
if 'modules.tornozelo.ui' in sys.modules:
    sys.modules['modules.tornozelo.ui'].db = local_db
    sys.modules['modules.tornozelo.ui'].conn = local_conn
    sys.modules['modules.tornozelo.ui'].invalidar_cache = fake.invalidar_cache
st.secrets = {'GENUA_EMULADOR': False}
st.session_state.setdefault('user_email', 'preview@example.invalid')
st.html('<div class="genua-ambiente">Prévia local · Dados fictícios · Sem conexão com o Firebase</div>')
exec(compile((ROOT / 'streamlit_app.py').read_text(), str(ROOT / 'streamlit_app.py'), 'exec'), {'__name__': '__main__'})
