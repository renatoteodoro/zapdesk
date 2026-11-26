# POP: Procedimento Operacional Padrao do ZapDesk

Documento de operacao. Serve para que qualquer pessoa do time execute o fluxo do mesmo jeito, e para treinar usuario-chave na implantacao.

## 1. Objetivo

Registrar, classificar e acompanhar chamados recebidos por canal de mensagem, com prazo definido por prioridade e medicao de atendimento.

## 2. Escopo

Abrange desde o recebimento da mensagem ate o encerramento do chamado e a leitura dos indicadores. Nao abrange desenvolvimento de solucao no cliente, apenas o fluxo de atendimento.

## 3. Papeis

- **Atendente nivel 1**: recebe, confirma o chamado e executa o primeiro diagnostico
- **Atendente nivel 2**: recebe o caso escalonado e resolve o incidente de maior complexidade
- **Usuario-chave do cliente**: pessoa treinada para abrir chamado do jeito certo e validar a solucao
- **Responsavel pela implantacao**: configura o canal, a chave de webhook e valida a ponta a ponta

## 4. Prioridade e prazo

| Prioridade | Criterio | Prazo de primeira resposta |
|---|---|---|
| P1 | Servico parado para todos, ou cliente em prejuizo direto | 4 horas |
| P2 | Servico degradado, ou area critica afetada | 8 horas |
| P3 | Incidencia sem impacto imediato na operacao | 24 horas |
| P4 | Solicitacao, duvida ou melhoria | 72 horas |

## 5. Passo a passo do atendimento

1. A mensagem chega pelo canal e o fluxo abre o chamado automaticamente
2. O atendente confere a categoria e a prioridade sugeridas. Se estiver errado, corrige no chamado e registra o motivo
3. O atendente responde ao cliente usando a resposta sugerida como base
4. O chamado e assumido, mudando o status para `em_andamento` e preenchendo o responsavel
5. Ao resolver, o status muda para `resolvido`. Isso preenche a data de resolucao e alimenta o MTTR
6. Se o cliente voltar com o mesmo problema dentro de sete dias, o chamado e reaberto e conta no indicador de reincidencia

## 6. Verificacao diaria

- Consultar `GET /metrics` e conferir chamados abertos, chamados com SLA estourado e MTTR do dia
- Todo chamado com SLA estourado deve ter justificativa registrada
- Chamado em `aberto` sem responsavel por mais de duas horas e desvio de processo

## 7. Implantacao em cliente novo

1. Criar a instancia da API e o banco em PostgreSQL
2. Configurar `WEBHOOK_KEY` e guardar a chave no cofre de segredos do cliente
3. Importar o fluxo do n8n e apontar a URL da API e o canal de notificacao
4. Testar a ponta a ponta com uma mensagem real e conferir o chamado no banco
5. Treinar o usuario-chave: como abrir chamado, o que e prioridade, o que fazer em P1
6. Entregar o resumo de indicadores e a rotina de verificacao diaria
7. Registrar a data de homologacao e o responsavel pelo aceite

## 8. Incidentes conhecidos

- **Chamado duplicado**: verificar se o canal reenviou o mesmo evento com `external_id` diferente. Se sim, o problema esta no canal, nao na API
- **API fora do ar**: o fluxo do n8n erra ao chamar a API. Conferir o log do container e a conectividade com o banco antes de reiniciar qualquer coisa
- **SLA estourado sem registro**: indica chamado aberto sem responsavel. Verificar o filtro de plantao

## 9. Historico

| Data | Versao | Alteracao |
|---|---|---|
| 26/11/2026 | 1.0 | Versao inicial |
