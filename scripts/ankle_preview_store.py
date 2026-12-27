"""Armazenamento somente local da prévia: não importa nem inicializa Firebase."""
import secrets
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
from google.api_core.datetime_helpers import DatetimeWithNanoseconds
from google.api_core.exceptions import AlreadyExists, FailedPrecondition


def _instante(valor):
    return DatetimeWithNanoseconds.from_rfc3339(valor)


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00', 'Z')


class PreviewDB:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as sql:
            sql.execute('CREATE TABLE IF NOT EXISTS documentos (colecao TEXT, id TEXT, payload TEXT NOT NULL, versao TEXT NOT NULL, PRIMARY KEY(colecao,id))')

    def connect(self):
        return sqlite3.connect(str(self.path), timeout=10)

    def seed(self, records):
        """Adiciona apenas IDs ausentes; preserva edições do usuário e evita duplicação."""
        with self.connect() as sql:
            sql.executemany('INSERT OR IGNORE INTO documentos VALUES (?,?,?,?)',
                [(r['collection'], r['id'], json.dumps(r['data'], ensure_ascii=False, allow_nan=False), _agora()) for r in records])

    def collection(self, name):
        return PreviewCollection(self, name)

    def write_option(self, last_update_time):
        return last_update_time

    def records(self, collection):
        with self.connect() as sql:
            return [{**json.loads(payload), '_doc_id': ident, '_versao': _instante(version).rfc3339()}
                    for ident, payload, version in sql.execute('SELECT id,payload,versao FROM documentos WHERE colecao=? ORDER BY id', (collection,))]


class PreviewCollection:
    def __init__(self, db, name):
        self.db, self.name = db, name

    def document(self, ident):
        return PreviewDocument(self.db, self.name, ident)

    def add(self, payload):
        ref = self.document(secrets.token_hex(16))
        result = ref.create(payload)
        return result.update_time, ref

    def where(self, campo, operador, valor):
        if operador != '==':
            raise ValueError('Filtro não suportado na prévia local.')
        return SimpleNamespace(stream=lambda: (doc for doc in self.stream() if doc.to_dict().get(campo) == valor))

    def stream(self):
        for row in self.db.records(self.name):
            ident = row.pop('_doc_id')
            versao = row.pop('_versao')
            yield SimpleNamespace(id=ident, to_dict=row.copy, update_time=_instante(versao))


class PreviewDocument:
    def __init__(self, db, collection, ident):
        self.db, self.collection, self.id = db, collection, ident

    def get(self):
        with self.db.connect() as sql:
            row = sql.execute('SELECT payload,versao FROM documentos WHERE colecao=? AND id=?', (self.collection, self.id)).fetchone()
        return SimpleNamespace(exists=row is not None, to_dict=lambda: json.loads(row[0]) if row else None,
                               update_time=_instante(row[1]) if row else None)

    def create(self, payload):
        return self._write(payload, None, True)

    def update(self, payload, option=None):
        return self._write(payload, option, False)

    def delete(self):
        with self.db.connect() as sql:
            sql.execute('DELETE FROM documentos WHERE colecao=? AND id=?', (self.collection, self.id))

    def _write(self, payload, version, create):
        with self.db.connect() as sql:
            sql.execute('BEGIN IMMEDIATE')
            row = sql.execute('SELECT payload,versao FROM documentos WHERE colecao=? AND id=?', (self.collection, self.id)).fetchone()
            if create and row:
                raise AlreadyExists('Documento local já existe.')
            if not create and (not row or (version is not None and _instante(row[1]) != version)):
                raise FailedPrecondition('Versão local mudou.')
            data = {} if create else json.loads(row[0])
            data.update(payload)
            now = _agora()
            sql.execute('INSERT OR REPLACE INTO documentos VALUES (?,?,?,?)',
                        (self.collection, self.id, json.dumps(data, ensure_ascii=False, allow_nan=False), now))
        return SimpleNamespace(update_time=_instante(now))


class PreviewConnection:
    def __init__(self, db):
        self.db = db

    def read(self, worksheet, **kwargs):
        return pd.DataFrame(self.db.records(worksheet))

    def read_paciente(self, worksheet, paciente):
        return pd.DataFrame([r for r in self.db.records(worksheet) if r.get('Paciente') == paciente])
