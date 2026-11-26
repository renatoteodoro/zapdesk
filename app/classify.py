"""Classificacao de chamado: categoria, prioridade e prazo de SLA.

A regra por palavra-chave e a base do sistema. Ela e previsivel, auditavel,
custa zero e funciona offline. O gancho para LLM existe apenas para o caso
ambiguo e fica desligado por padrao.
"""
from __future__ import annotations

import os
import unicodedata

SLA_HORAS = {"P1": 4, "P2": 8, "P3": 24, "P4": 72}

PALAVRAS_CATEGORIA = {
    "rede": ["internet", "caiu", "conexao", "wifi", "roteador", "lentidao", "lento", "ping", "cabo"],
    "acesso": ["senha", "login", "acesso", "bloqueado", "usuario", "permissao", "entrar", "conta"],
    "equipamento": ["computador", "notebook", "impressora", "monitor", "teclado", "mouse", "nao liga", "tela"],
    "software": ["sistema", "programa", "erro", "travando", "atualizacao", "instalar", "aplicativo"],
}

PALAVRAS_URGENCIA = ["urgente", "parado", "todos", "emergencia", "critico", "caiu tudo", "nao funciona nada", "prejuizo"]


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode("ascii")
    return sem_acento.lower()


def classificar_categoria(texto: str) -> tuple[str, int]:
    """Devolve a categoria e quantas palavras-chave casaram."""
    alvo = _normalizar(texto)
    melhor, acertos = "outro", 0
    for categoria, palavras in PALAVRAS_CATEGORIA.items():
        encontrados = sum(1 for p in palavras if p in alvo)
        if encontrados > acertos:
            melhor, acertos = categoria, encontrados
    return melhor, acertos


def classificar_prioridade(texto: str, categoria: str, acertos: int) -> str:
    alvo = _normalizar(texto)
    urgente = any(p in alvo for p in PALAVRAS_URGENCIA)
    if urgente and categoria in ("rede", "acesso"):
        return "P1"
    if urgente:
        return "P2"
    if acertos == 0:
        return "P4"
    if categoria in ("rede", "acesso"):
        return "P2"
    return "P3"


def sla_da_prioridade(prioridade: str) -> int:
    return SLA_HORAS.get(prioridade, 72)


def resposta_sugerida(categoria: str, prioridade: str) -> str:
    sla = sla_da_prioridade(prioridade)
    assunto = {
        "rede": "conexao",
        "acesso": "acesso ao sistema",
        "equipamento": "equipamento",
        "software": "sistema",
        "outro": "solicitacao",
    }.get(categoria, "solicitacao")
    return (
        f"Recebemos seu chamado sobre {assunto}. "
        f"Ele foi registrado com prioridade {prioridade} e retornamos em ate {sla} horas."
    )


def classificar(texto: str) -> dict:
    """Classificacao padrao, sem LLM. Retorna categoria, prioridade, sla e resposta."""
    categoria, acertos = classificar_categoria(texto)
    prioridade = classificar_prioridade(texto, categoria, acertos)
    return {
        "categoria": categoria,
        "prioridade": prioridade,
        "sla_horas": sla_da_prioridade(prioridade),
        "resposta_sugerida": resposta_sugerida(categoria, prioridade),
        "origem": "regra",
    }


def llm_disponivel() -> bool:
    return bool(os.getenv("LLM_API_KEY"))


def classificar_com_llm(texto: str) -> dict:
    """Gancho de evolucao.

    A regra continua sendo o caminho padrao. O LLM entra quando a mensagem e
    curta ou ambigua, e a decisao dele deve ser registrada em log para auditoria.
    Implementacao fica fora do escopo desta demonstracao, de proposito: o
    projeto mostra onde a peca encaixa, nao uma chamada de API sem tratamento.
    """
    base = classificar(texto)
    if base["categoria"] == "outro" and llm_disponivel():
        base["origem"] = "regra_mais_llm_pendente"
    return base
