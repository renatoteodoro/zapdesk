# Decisoes tecnicas e trade-offs

Registro do porque de cada escolha, para que a proxima pessoa nao refaca a discussao.

## Camada de banco propria, sem ORM

A API precisa rodar em SQLite para demonstracao e em PostgreSQL em producao. Um ORM resolveria, mas adicionaria dependencia e esconderia o SQL, justamente o que se quer mostrar em um projeto de integracao.

A camada em `app/db.py` escreve SQL com marcador `?` e traduz para `%s` no Postgres. O custo e manter dois DDLs. O ganho e que o comportamento e identico nos dois bancos e o SQL fica visivel.

## Idempotencia por external_id

Canal de mensagem reenvia evento, seja por retry do provedor, seja por duplicidade do webhook. Sem chave unica, o mesmo problema vira dois chamados e todos os indicadores mentem.

A restricao `UNIQUE` fica no banco, nao na aplicacao. Isso protege contra concorrencia, que e o caso real: duas chamadas chegando ao mesmo tempo.

## Classificacao por regra, com LLM opcional

Regra por palavra-chave e previsivel, auditavel, gratuita e funciona offline. LLM acerta mais em mensagem ambigua, mas custa por chamado, adiciona latencia e introduz variabilidade na classificacao.

A escolha foi comecar pela regra e deixar o gancho pronto em `classify.py`. O LLM entra para o caso `outro`, onde a regra falhou, e a decisao dele deve ir para log.

O que se perde: mensagem muito curta ou ironica. O que se ganha: previsibilidade no volume e custo zero no caminho comum.

## SLA calculado e gravado no chamado

O prazo e calculado na abertura e persistido na coluna `prazo`. Nao e recalculado na leitura.

Isso permite que qualquer consumidor, o n8n, o painel ou uma consulta manual no banco, leia o mesmo prazo. Recalcular no cliente abriria espaco para divergencia entre sistemas.

## Notificacao fora da API

A API nao sabe enviar Slack nem e-mail. Quem notifica e o n8n.

Motivo: canal de notificacao muda com o cliente. Colocar isso na API obrigaria a alterar e redeployar o servico a cada cliente novo.

## O que ficou de fora, de proposito

- **Autenticacao de usuario**: e projeto de demonstracao, a API escuta em rede local. Em producao entra OAuth ou chave por cliente
- **Painel visual**: as metricas sao API. Um painel em Grafana ou um front proprio seria a proxima camada
- **Fila assincrona**: hoje a chamada e sincrona. Com volume alto, entra fila para nao perder mensagem em pico

## Proximos passos

1. Classificacao assistida por LLM no caso ambiguo, com registro de decisao
2. Painel de indicadores em Grafana lendo o Postgres
3. Fila entre webhook e API, com retry e dead letter
4. Teste de carga para descobrir o limite antes do cliente descobrir
