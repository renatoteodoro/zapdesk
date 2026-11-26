"""API do ZapDesk: recebe mensagem, abre chamado e mede o atendimento."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query

from .classify import classificar
from .db import connect, execute, init_db, is_postgres, one, rows
from .metrics import resumo
from .schemas import AtualizacaoChamado, Chamado, ChamadoCriado, MensagemEntrada

WEBHOOK_KEY = os.getenv("WEBHOOK_KEY", "")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="ZapDesk",
    summary="Service desk por WhatsApp com triagem automatica e metricas de SLA",
    version="1.0.0",
    lifespan=lifespan,
)


def exigir_chave(x_webhook_key: Optional[str] = Header(default=None)) -> None:
    """Protege as rotas de entrada quando WEBHOOK_KEY estiver configurada."""
    if not WEBHOOK_KEY:
        return
    if x_webhook_key != WEBHOOK_KEY:
        raise HTTPException(status_code=401, detail="chave de webhook invalida")


@app.get("/health", tags=["infra"])
def health() -> dict:
    return {"status": "ok", "banco": "postgresql" if is_postgres() else "sqlite"}


@app.post("/webhook/mensagem", response_model=ChamadoCriado, tags=["entrada"],
          dependencies=[Depends(exigir_chave)])
def receber_mensagem(msg: MensagemEntrada) -> ChamadoCriado:
    """Recebe a mensagem do canal, classifica e abre o chamado.

    A idempotencia usa external_id: o mesmo evento reenviado pelo canal nao
    cria chamado novo, devolve o existente com duplicado=true.
    """
    agora = datetime.now()

    with connect() as conn:
        if msg.external_id:
            existente = one(conn, "SELECT * FROM tickets WHERE external_id = ?", (msg.external_id,))
            if existente:
                return ChamadoCriado(
                    ticket_id=existente["id"],
                    categoria=existente["categoria"],
                    prioridade=existente["prioridade"],
                    sla_horas=existente["sla_horas"],
                    prazo=existente["prazo"],
                    duplicado=True,
                    resposta_sugerida="Chamado ja registrado anteriormente para esta mensagem.",
                )

        resultado = classificar(msg.texto)
        agora = agora.replace(microsecond=0)
        prazo = agora + timedelta(hours=resultado["sla_horas"])

        sql = (
            "INSERT INTO tickets (external_id, canal, remetente, nome, texto, categoria, prioridade,"
            " status, sla_horas, prazo, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
        )
        if is_postgres():
            sql += " RETURNING id"
        novo_id = execute(
            conn,
            sql,
            (
                msg.external_id, msg.canal, msg.remetente, msg.nome, msg.texto,
                resultado["categoria"], resultado["prioridade"], "aberto",
                resultado["sla_horas"], prazo.isoformat(timespec="seconds"),
                agora.isoformat(timespec="seconds"), agora.isoformat(timespec="seconds"),
            ),
        )

    return ChamadoCriado(
        ticket_id=int(novo_id),
        categoria=resultado["categoria"],
        prioridade=resultado["prioridade"],
        sla_horas=resultado["sla_horas"],
        prazo=prazo,
        duplicado=False,
        resposta_sugerida=resultado["resposta_sugerida"],
    )


def _montar(linha: dict) -> Chamado:
    prazo = datetime.fromisoformat(str(linha["prazo"]))
    estourado = linha["status"] in ("aberto", "em_andamento") and prazo < datetime.now()
    return Chamado(
        id=linha["id"],
        external_id=linha["external_id"],
        canal=linha["canal"],
        remetente=linha["remetente"],
        nome=linha["nome"],
        texto=linha["texto"],
        categoria=linha["categoria"],
        prioridade=linha["prioridade"],
        status=linha["status"],
        responsavel=linha["responsavel"],
        sla_horas=linha["sla_horas"],
        prazo=prazo,
        created_at=datetime.fromisoformat(str(linha["created_at"])),
        updated_at=datetime.fromisoformat(str(linha["updated_at"])),
        resolved_at=datetime.fromisoformat(str(linha["resolved_at"])) if linha["resolved_at"] else None,
        sla_estourado=estourado,
    )


@app.get("/tickets", response_model=list[Chamado], tags=["chamados"])
def listar_tickets(
    status: Optional[str] = Query(default=None),
    prioridade: Optional[str] = Query(default=None),
    limite: int = Query(default=50, ge=1, le=200),
) -> list[Chamado]:
    filtros, valores = [], []
    if status:
        filtros.append("status = ?")
        valores.append(status)
    if prioridade:
        filtros.append("prioridade = ?")
        valores.append(prioridade)
    onde = (" WHERE " + " AND ".join(filtros)) if filtros else ""
    with connect() as conn:
        lista = rows(conn, f"SELECT * FROM tickets{onde} ORDER BY id DESC LIMIT ?", (*valores, limite))
    return [_montar(linha) for linha in lista]


@app.get("/tickets/{ticket_id}", response_model=Chamado, tags=["chamados"])
def obter_ticket(ticket_id: int) -> Chamado:
    with connect() as conn:
        linha = one(conn, "SELECT * FROM tickets WHERE id = ?", (ticket_id,))
    if not linha:
        raise HTTPException(status_code=404, detail="chamado nao encontrado")
    return _montar(linha)


@app.patch("/tickets/{ticket_id}", response_model=Chamado, tags=["chamados"])
def atualizar_ticket(ticket_id: int, dados: AtualizacaoChamado) -> Chamado:
    with connect() as conn:
        linha = one(conn, "SELECT * FROM tickets WHERE id = ?", (ticket_id,))
        if not linha:
            raise HTTPException(status_code=404, detail="chamado nao encontrado")

        agora = datetime.now().isoformat(timespec="seconds")
        campos, valores = ["updated_at = ?"], [agora]

        if dados.status:
            campos.append("status = ?")
            valores.append(dados.status)
            if dados.status == "resolvido":
                campos.append("resolved_at = ?")
                valores.append(agora)
        if dados.responsavel is not None:
            campos.append("responsavel = ?")
            valores.append(dados.responsavel)

        execute(conn, f"UPDATE tickets SET {', '.join(campos)} WHERE id = ?", (*valores, ticket_id))
        atualizado = one(conn, "SELECT * FROM tickets WHERE id = ?", (ticket_id,))

    return _montar(atualizado)


@app.get("/metrics", tags=["indicadores"])
def metricas() -> dict:
    """Indicadores operacionais: volume, MTTR, aderencia ao SLA e distribuicao."""
    with connect() as conn:
        return resumo(conn)
