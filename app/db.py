"""Camada de acesso ao banco, compativel com SQLite e PostgreSQL.

A aplicacao escreve SQL com marcador "?" e esta camada traduz para "%s" quando
o destino e PostgreSQL. E a mesma aplicacao nos dois modos.
"""
from __future__ import annotations

import contextlib
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./zapdesk.db")


def is_postgres() -> bool:
    return DATABASE_URL.startswith("postgres")


def _normalize_pg_url(url: str) -> str:
    for prefixo in ("postgresql+psycopg://", "postgres://"):
        if url.startswith(prefixo):
            return url.replace(prefixo, "postgresql://", 1)
    return url


def placeholder() -> str:
    return "%s" if is_postgres() else "?"


@contextlib.contextmanager
def connect():
    if is_postgres():
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(_normalize_pg_url(DATABASE_URL), row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
    else:
        import sqlite3

        caminho = DATABASE_URL.replace("sqlite:///", "")
        conn = sqlite3.connect(caminho)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def _sql(sql: str) -> str:
    return sql.replace("?", placeholder())


def rows(conn, sql: str, params: tuple = ()) -> list[dict]:
    cur = conn.cursor()
    cur.execute(_sql(sql), params)
    if cur.description is None:
        return []
    colunas = [d[0] for d in cur.description]
    return [dict(zip(colunas, linha)) for linha in cur.fetchall()]


def one(conn, sql: str, params: tuple = ()) -> dict | None:
    resultado = rows(conn, sql, params)
    return resultado[0] if resultado else None


def execute(conn, sql: str, params: tuple = ()) -> int | None:
    """Executa e devolve o id gerado quando houver."""
    cur = conn.cursor()
    if is_postgres() and "RETURNING" in sql.upper():
        cur.execute(_sql(sql), params)
        linha = cur.fetchone()
        if not linha:
            return None
        return linha["id"] if isinstance(linha, dict) else linha[0]
    cur.execute(_sql(sql), params)
    return cur.lastrowid if not is_postgres() else None


DDL_SQLITE = [
    """CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        external_id TEXT UNIQUE,
        canal TEXT NOT NULL,
        remetente TEXT NOT NULL,
        nome TEXT,
        texto TEXT NOT NULL,
        categoria TEXT NOT NULL,
        prioridade TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'aberto',
        responsavel TEXT,
        sla_horas INTEGER NOT NULL,
        prazo TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        resolved_at TEXT
    )""",
    "CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status)",
    "CREATE INDEX IF NOT EXISTS idx_tickets_prazo ON tickets(prazo)",
]

DDL_PG = [
    """CREATE TABLE IF NOT EXISTS tickets (
        id BIGSERIAL PRIMARY KEY,
        external_id TEXT UNIQUE,
        canal TEXT NOT NULL,
        remetente TEXT NOT NULL,
        nome TEXT,
        texto TEXT NOT NULL,
        categoria TEXT NOT NULL,
        prioridade TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'aberto',
        responsavel TEXT,
        sla_horas INTEGER NOT NULL,
        prazo TIMESTAMPTZ NOT NULL,
        created_at TIMESTAMPTZ NOT NULL,
        updated_at TIMESTAMPTZ NOT NULL,
        resolved_at TIMESTAMPTZ
    )""",
    "CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status)",
    "CREATE INDEX IF NOT EXISTS idx_tickets_prazo ON tickets(prazo)",
]


def init_db() -> None:
    with connect() as conn:
        for comando in (DDL_PG if is_postgres() else DDL_SQLITE):
            conn.cursor().execute(comando)
