"""Conexão com o banco do PlimPlan Pro.

Com a variável DATABASE_URL definida (produção, Neon), usa PostgreSQL.
Sem ela (desenvolvimento local), usa o arquivo SQLite de config.py.
As consultas são escritas com "?" e convertidas para "%s" no PostgreSQL.
"""
import os
import sqlite3
from contextlib import contextmanager

from config import Config

DATABASE_URL = os.environ.get('DATABASE_URL')
USA_POSTGRES = bool(DATABASE_URL)

if USA_POSTGRES:
    import psycopg
    from psycopg.rows import dict_row

    ErroIntegridade = psycopg.IntegrityError
    ErroBanco = psycopg.Error
else:
    ErroIntegridade = sqlite3.IntegrityError
    ErroBanco = sqlite3.Error


def caminho_sqlite():
    return Config.SQLALCHEMY_DATABASE_URI.replace('sqlite:///', '')


class _CursorPostgres:
    """Cursor que aceita os marcadores "?" do SQLite."""

    def __init__(self, cursor):
        self._cursor = cursor

    def execute(self, sql, params=()):
        self._cursor.execute(sql.replace('?', '%s'), params)
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()


class _ConexaoPostgres:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _CursorPostgres(self._conn.cursor())

    def commit(self):
        self._conn.commit()


@contextmanager
def conectar():
    if USA_POSTGRES:
        conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=15)
        try:
            yield _ConexaoPostgres(conn)
        finally:
            conn.close()
    else:
        conn = sqlite3.connect(caminho_sqlite(), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            yield conn
        finally:
            conn.close()
