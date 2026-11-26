"""Testes de contrato da API."""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'teste.db'}")
    monkeypatch.delenv("WEBHOOK_KEY", raising=False)
    import app.db as db
    import app.main as main
    importlib.reload(db)
    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c


def abrir(client, texto="a internet caiu de novo", external_id=None, remetente="5548999990000"):
    payload = {"canal": "whatsapp", "remetente": remetente, "texto": texto}
    if external_id:
        payload["external_id"] = external_id
    return client.post("/webhook/mensagem", json=payload)


def test_health(client):
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "ok"


def test_abre_chamado_de_rede_com_prioridade_p2(client):
    resposta = abrir(client)
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["categoria"] == "rede"
    assert corpo["prioridade"] == "P2"
    assert corpo["sla_horas"] == 8
    assert corpo["duplicado"] is False
    assert corpo["ticket_id"] > 0


def test_mensagem_urgente_sobe_para_p1(client):
    corpo = abrir(client, texto="urgente, caiu tudo aqui no mercado").json()
    assert corpo["prioridade"] == "P1"
    assert corpo["sla_horas"] == 4


def test_idempotencia_nao_duplica_chamado(client):
    primeiro = abrir(client, external_id="wamid.ABC123").json()
    segundo = abrir(client, external_id="wamid.ABC123").json()
    assert segundo["duplicado"] is True
    assert segundo["ticket_id"] == primeiro["ticket_id"]

    listagem = client.get("/tickets").json()
    assert len(listagem) == 1


def test_categoria_acesso(client):
    corpo = abrir(client, texto="esqueci a senha, nao consigo entrar no login").json()
    assert corpo["categoria"] == "acesso"


def test_categoria_equipamento(client):
    corpo = abrir(client, texto="a impressora nao liga e o monitor apagou").json()
    assert corpo["categoria"] == "equipamento"


def test_resolver_preenche_data_e_alimenta_mttr(client):
    ticket = abrir(client).json()["ticket_id"]
    resposta = client.patch(f"/tickets/{ticket}", json={"status": "resolvido", "responsavel": "Renato"})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["status"] == "resolvido"
    assert corpo["responsavel"] == "Renato"
    assert corpo["resolved_at"] is not None

    metricas = client.get("/metrics").json()
    assert metricas["total"] == 1
    assert metricas["resolvidos"] == 1
    assert metricas["mttr_horas"] is not None
    assert metricas["percentual_resolvido_dentro_do_sla"] == 100.0


def test_ticket_inexistente_devolve_404(client):
    assert client.get("/tickets/9999").status_code == 404


def test_filtro_por_prioridade(client):
    abrir(client, texto="urgente, a internet caiu tudo aqui")
    abrir(client, texto="queria instalar um programa novo")
    p1 = client.get("/tickets", params={"prioridade": "P1"}).json()
    assert all(t["prioridade"] == "P1" for t in p1)
    assert len(p1) == 1


def test_urgencia_sem_categoria_conhecida_fica_em_p2(client):
    """Urgencia sozinha nao promove para P1: sem categoria critica, fica P2."""
    corpo = abrir(client, texto="urgente, preciso de ajuda").json()
    assert corpo["categoria"] == "outro"
    assert corpo["prioridade"] == "P2"


def test_chave_de_webhook_obrigatoria_quando_configurada(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'auth.db'}")
    monkeypatch.setenv("WEBHOOK_KEY", "segredo")
    import app.db as db
    import app.main as main
    importlib.reload(db)
    importlib.reload(main)
    with TestClient(main.app) as c:
        assert c.post("/webhook/mensagem", json={"canal": "whatsapp", "remetente": "5548", "texto": "oi"}).status_code == 401
        ok = c.post("/webhook/mensagem",
                    json={"canal": "whatsapp", "remetente": "5548", "texto": "a internet caiu"},
                    headers={"X-Webhook-Key": "segredo"})
        assert ok.status_code == 200
