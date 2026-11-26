"""Calculo dos indicadores operacionais."""
from __future__ import annotations

from datetime import datetime

from .db import one, rows


def _now() -> datetime:
    return datetime.now()


def resumo(conn) -> dict:
    total = one(conn, "SELECT COUNT(*) AS n FROM tickets")["n"]
    abertos = one(conn, "SELECT COUNT(*) AS n FROM tickets WHERE status IN ('aberto','em_andamento')")["n"]
    resolvidos = one(conn, "SELECT COUNT(*) AS n FROM tickets WHERE status = 'resolvido'")["n"]

    agora = _now().isoformat(timespec="seconds")
    estourados = one(
        conn,
        "SELECT COUNT(*) AS n FROM tickets WHERE status IN ('aberto','em_andamento') AND prazo < ?",
        (agora,),
    )["n"]

    mttr = None
    linhas = rows(conn, "SELECT created_at, resolved_at FROM tickets WHERE resolved_at IS NOT NULL")
    duracoes = []
    for linha in linhas:
        try:
            inicio = datetime.fromisoformat(str(linha["created_at"]))
            fim = datetime.fromisoformat(str(linha["resolved_at"]))
            duracoes.append((fim - inicio).total_seconds() / 3600)
        except (ValueError, TypeError):
            continue
    if duracoes:
        mttr = round(sum(duracoes) / len(duracoes), 2)

    dentro_do_sla = 0
    for linha in rows(conn, "SELECT created_at, resolved_at, prazo FROM tickets WHERE resolved_at IS NOT NULL"):
        try:
            resolvido = datetime.fromisoformat(str(linha["resolved_at"]))
            prazo = datetime.fromisoformat(str(linha["prazo"]))
            if resolvido <= prazo:
                dentro_do_sla += 1
        except (ValueError, TypeError):
            continue

    percentual_sla = round(100 * dentro_do_sla / len(duracoes), 1) if duracoes else None

    por_categoria = rows(conn, "SELECT categoria, COUNT(*) AS n FROM tickets GROUP BY categoria ORDER BY n DESC")
    por_prioridade = rows(conn, "SELECT prioridade, COUNT(*) AS n FROM tickets GROUP BY prioridade ORDER BY prioridade")

    return {
        "total": total,
        "abertos": abertos,
        "resolvidos": resolvidos,
        "sla_estourado_agora": estourados,
        "mttr_horas": mttr,
        "percentual_resolvido_dentro_do_sla": percentual_sla,
        "por_categoria": [{"categoria": r["categoria"], "total": r["n"]} for r in por_categoria],
        "por_prioridade": [{"prioridade": r["prioridade"], "total": r["n"]} for r in por_prioridade],
    }
