"""Contratos de entrada e saida da API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

StatusTicket = Literal["aberto", "em_andamento", "resolvido", "cancelado"]


class MensagemEntrada(BaseModel):
    canal: str = Field(..., min_length=1, max_length=32)
    remetente: str = Field(..., min_length=3, max_length=64)
    texto: str = Field(..., min_length=1, max_length=4000)
    nome: Optional[str] = Field(default=None, max_length=120)
    external_id: Optional[str] = Field(default=None, max_length=200)


class ChamadoCriado(BaseModel):
    ticket_id: int
    categoria: str
    prioridade: str
    sla_horas: int
    prazo: datetime
    duplicado: bool
    resposta_sugerida: str


class Chamado(BaseModel):
    id: int
    external_id: Optional[str]
    canal: str
    remetente: str
    nome: Optional[str]
    texto: str
    categoria: str
    prioridade: str
    status: StatusTicket
    responsavel: Optional[str]
    sla_horas: int
    prazo: datetime
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    sla_estourado: bool


class AtualizacaoChamado(BaseModel):
    status: Optional[StatusTicket] = None
    responsavel: Optional[str] = Field(default=None, max_length=120)
