# ZapDesk

Service desk para pequenas empresas que atendem chamado por WhatsApp, com triagem automática, fila no banco e métricas de SLA.

> Projeto de portfólio. Demonstra integração entre sistemas com API REST, recepção de webhook, orquestração de fluxo em n8n, persistência em PostgreSQL e acompanhamento de indicadores operacionais (SLA, MTTR, reabertura).

## O problema

Pequena empresa raramente tem ferramenta de chamado. O suporte acontece no WhatsApp do dono ou do técnico, sem registro, sem prazo e sem histórico. Quando o volume cresce, ninguém sabe quantos chamados estão abertos, qual demora mais ou qual cliente está sempre com o mesmo problema.

O ZapDesk resolve a parte chata desse fluxo: recebe a mensagem, classifica por categoria e prioridade, abre o chamado com prazo calculado, avisa quem precisa ser avisado e mede o que aconteceu.

## Arquitetura

```
WhatsApp / Telegram / formulário
              |
              v
        webhook (n8n)
              |
              v
   POST /webhook/mensagem  -->  API FastAPI
              |                    |
              |                    v
              |             classificador (regra + LLM opcional)
              |                    |
              v                    v
     roteamento por prioridade   PostgreSQL
              |
              v
   notificação (Slack, e-mail ou grupo)
```

O n8n faz o papel de orquestrador: recebe o evento do canal, chama a API, decide para onde encaminhar conforme a prioridade e registra o retorno. A API concentra a regra de negócio e o banco.

## O que o projeto faz

- Recebe mensagem por webhook, com chave de idempotência para não duplicar chamado
- Classifica em categoria (rede, acesso, equipamento, software, outro) e prioridade (P1 a P4)
- Calcula prazo de atendimento por prioridade e marca SLA estourado quando vence
- Registra responsável, status e data de resolução
- Expõe métricas: total, abertos, resolvidos, MTTR em horas, percentual dentro do SLA, distribuição por categoria e prioridade
- Responde com uma sugestão de retorno ao cliente, para o atendente copiar e colar
- Documenta o procedimento operacional padrão em `docs/POP.md`

## Stack

- Python 3.14 e FastAPI
- Camada de banco própria, compatível com SQLite (demonstração) e PostgreSQL (produção)
- n8n para orquestração do fluxo
- Docker Compose para subir API, PostgreSQL e n8n juntos
- pytest para os testes de contrato da API

## Como rodar

### Modo rápido, sem instalar banco

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Abre em `http://127.0.0.1:8000/docs`. O banco é um arquivo SQLite local, criado sozinho.

### Modo completo, com PostgreSQL e n8n

```bash
cp .env.example .env
docker compose up --build
```

- API: `http://localhost:8000/docs`
- n8n: `http://localhost:5678`
- PostgreSQL: `localhost:5432`

Importe o fluxo `n8n/triagem-chamados.json` na interface do n8n e ajuste a URL da API e as credenciais de notificação.

## Exemplo de uso

```bash
curl -X POST http://127.0.0.1:8000/webhook/mensagem \
  -H "Content-Type: application/json" \
  -d '{
    "canal": "whatsapp",
    "remetente": "5548999990000",
    "nome": "Mercado Bom Preco",
    "texto": "a internet caiu de novo, o sistema nao abre",
    "external_id": "wamid.ABC123"
  }'
```

Resposta:

```json
{
  "ticket_id": 1,
  "categoria": "rede",
  "prioridade": "P2",
  "sla_horas": 8,
  "prazo": "2026-11-26T20:00:00",
  "duplicado": false,
  "resposta_sugerida": "Recebemos seu chamado sobre conexao. Ja estamos verificando e retornamos em ate 8 horas."
}
```

## Métricas

```
GET /metrics
```

Devolve total de chamados, abertos, resolvidos, MTTR em horas, percentual dentro do SLA, e a distribuição por categoria e prioridade. É o número que interessa em entrevista: não basta abrir chamado, tem que medir.

## Testes

```bash
pytest -q
```

Os testes cobrem criação, idempotência, classificação, transição de status, cálculo de SLA e métricas.

## Estrutura

```
app/
  main.py        rotas HTTP
  db.py          camada de banco, SQLite e PostgreSQL
  schemas.py     contratos de entrada e saída
  classify.py    classificação de categoria, prioridade e SLA
  metrics.py     cálculo dos indicadores
n8n/
  triagem-chamados.json   fluxo de orquestração
docs/
  POP.md         procedimento operacional padrão
  ARQUITETURA.md decisões técnicas e trade-offs
tests/
  test_api.py
```

## Decisões técnicas que valem explicação

**Chave de idempotência.** Canal de mensagem reenvia evento. Sem `external_id` único, o mesmo problema vira dois chamados e a métrica mente. A API trata isso no banco, não no fluxo.

**Classificação por regra, com LLM opcional.** Regra é previsível, auditável, custa zero e funciona offline. O LLM entra quando a mensagem é ambígua, e o projeto deixa isso explícito em `classify.py`. Trocar tudo por LLM seria elegante na demonstração e caro na operação.

**SLA calculado no banco, não no cliente.** O prazo é gravado junto com o chamado. Assim qualquer consumidor, seja o n8n, seja o painel, lê o mesmo prazo.

**SQLite para demonstração, PostgreSQL para produção.** A camada de banco escreve SQL com marcador `?` e adapta para `%s` quando o destino é Postgres. É a mesma aplicação nos dois modos, o que evita a surpresa clássica de funcionar no ambiente de teste e quebrar em produção.

## Limites conhecidos

- Não tem autenticação de usuário. É projeto de demonstração, e a API escuta em rede local
- A notificação no fluxo do n8n é um nó de HTTP genérico, que precisa ser apontado para o canal real do cliente
- Não tem interface visual de painel. As métricas são consumidas via API, o que é suficiente para o escopo
- A classificação por palavra-chave erra em mensagem muito curta ou irônica. O caminho de evolução está descrito em `docs/ARQUITETURA.md`

## Licença

MIT.
