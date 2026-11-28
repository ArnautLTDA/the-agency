# Arquitetura Técnica MVP-First — Refatoração Modular com LangGraph

> **Referência Visual:** [arquitetura-refatoracao-langgraph.excalidraw](file:///home/joao/projetos/the%20agency/docs/diagrams/arquitetura-refatoracao-langgraph.excalidraw) ([PNG](file:///home/joao/projetos/the%20agency/docs/diagrams/arquitetura-refatoracao-langgraph.png) | [SVG](file:///home/joao/projetos/the%20agency/docs/diagrams/arquitetura-refatoracao-langgraph.svg))  
> **Código Legado Arquivado:** branch `archive/engine-v1` (histórico preservado para consulta e extração pontual)  
> **Diretriz:** Documento estritamente arquitetural (contratos, limites de módulo, fluxos LangGraph, ferramentas MCP e critérios de entrega por etapa).

---

## 1. Objetivo e Princípios da Refatoração

A refatoração reconstrói o `engine-core` (`:8000`) do zero de forma **modular, enxuta e incremental**, mantendo intactos os **11 microsserviços MCP** e o pacote compartilhado `services/common` já validados na Fase 1.

### Regras Invioláveis do Novo Núcleo
1. **Módulos pequenos e de responsabilidade única:** nenhum arquivo do novo `engine` deve ultrapassar ~200 linhas ou misturar transporte HTTP, orquestração de fluxo, chamada de LLM e persistência no mesmo arquivo.
2. **Ordem MVP-First (o crucial primeiro):** conforme [roadmap.md](file:///home/joao/projetos/the%20agency/docs/roadmap.md#L137-L145) e [pitch-e-funcionamento.md](file:///home/joao/projetos/the%20agency/docs/pitch-e-funcionamento.md#L161-L164), o **C-Suite (`DeliberationGraph`)** e o **Cockpit Web (`:3000`)** ficam **fora do MVP** (V2 / Standby). No MVP, decisões e aprovações vão direto para João via **Telegram (`:3008`)** com tabela simples em `config/pricing.yaml`.
3. **LangGraph apenas para fluxo e estado:** o `StateGraph` orquestra passos, desvios, `interrupt()` e checkpoints. Chamadas à LLM usam `litellm.acompletion()` direto (sem wrappers pesados de LangChain), e ferramentas passam exclusivamente pelo `mcp_hub.py`.
4. **Sem complexidade prematura no MVP 1:**
   * Sem `worker/pool.py` ou `recovery.py` dedicados no MVP 1 — concorrência inicial protegida com `asyncio.Semaphore(N)` no router; fila durável e `prefetch_count` entram com o **RabbitMQ** no MVP 2.
   * Sem `api/sse.py` (`/events/stream`) no MVP 1 — acompanhamento via logs estruturados e `GET /api/v1/run/{id}`; streaming ao vivo entra apenas quando houver UI (V2).
   * Sem API externa de câmbio USD/BRL ou cálculo financeiro em R$ em runtime — a telemetria grava **apenas métricas brutas de tokens**; valores financeiros são calculados posteriormente na análise/relatório.

---

## 2. Estrutura Modular Alvo (`services/engine/`)

```text
services/engine/
├── config/
│   ├── pricing.yaml            # Tabela simples de preços do MVP (substitui CRO dinâmico)
│   └── profiles/pipeline/      # Perfis declarativos YAML (allowed_tools, modelo, prompt)
├── src/
│   ├── main.py                 # App FastAPI + lifespan mínimo
│   ├── config.py               # Fail-fast boot via pydantic-settings (.env)
│   ├── api/
│   │   ├── router.py           # REST (/run, /resume, /run/{id}, /health) + Semaphore
│   │   └── auth.py             # Validação X-Agency-Key (reuso de services/common)
│   ├── graphs/
│   │   ├── orchestrator.py     # AgencyOrchestratorGraph (roteador pai)
│   │   ├── agent_loop.py       # Subgrafo 1: AgentLoopGraph (MVP 1)
│   │   ├── sales_pipeline.py   # Subgrafo 2: SalesPipelineGraph (MVP 3)
│   │   └── delivery_factory.py # Subgrafo 3: DeliveryFactoryGraph (MVP 4)
│   ├── state/
│   │   ├── schemas.py          # Estados tipados dos grafos (TypedDict / Pydantic)
│   │   └── checkpointer.py     # AsyncSqliteSaver (MVP) -> PostgresSaver (V2)
│   └── adapters/               # Módulos plugáveis FORA dos grafos
│       ├── llm_gateway.py      # LiteLLM direto + fallback 429 + payload bruto
│       ├── mcp_hub.py          # Único cliente MCP SSE (tools/list + tools/call)
│       ├── telemetry.py        # Persistência SQLite WAL (AgentRun, AuditLog, tokens brutos)
│       └── event_bus.py        # Wrapper RabbitMQ (plugado somente no MVP 2+)
└── tests/
```

---

## 3. Camada 1 — Controle Direto (MVP) e Borda de Comunicação

| Componente | Porta | Papel no MVP | Observação Arquitetural |
| :--- | :---: | :--- | :--- |
| **João (Decisor)** | — | Aprova demos, copy, orçamentos e deploys | Orçamento autônomo R$ 0,00; retoma grafos via `interrupt()` / `resume` |
| **Telegram Gateway** | `:3008` | **Governança ativa do MVP** | Envia alertas e botões de aprovação (`/status`, `/pausar`, `/retomar`, `/aprovar`) |
| **Ingress Guardrail** | `:3007` | Filtro obrigatório de entrada | Llama Guard 3 (<150ms contra prompt injection) + Whisper (.ogg <500ms) |
| **WhatsApp Gateway** | `:3005` | Canal externo com leads/clientes | Node.js Baileys + Humanizer; toda entrada passa pelo Guardrail antes do Engine |
| **Cockpit Web** | `:3000` | **Postergado (Fase 6 / V2)** | Sem UI web no MVP; controle 100% via Telegram + CLI/HTTP |

---

## 4. Camada 2 — `Engine-Core (:8000)` e Orquestração LangGraph

### 4.1 Borda HTTP e Configuração (`api/` + `config/`)
* **`POST /api/v1/run`:** recebe `agent_id`, `task`, `workspace_dir` (opcional) e `max_iterations` (padrão `25`). Retorna `202 Accepted` com `run_id` e `thread_id`, executando sob `asyncio.Semaphore(MAX_CONCURRENT_AGENTS)`.
* **`POST /api/v1/run/{run_id}/resume`:** injeta a decisão humana de João (aprovado/rejeitado/feedback) no `thread_id` pausado por `interrupt()` e retoma o grafo do ponto exato de parada.
* **`GET /api/v1/run/{run_id}`:** consulta estado (`queued`, `running`, `waiting_approval`, `completed`, `failed`, `interrupted`), iterações e totais brutos de tokens.
* **`GET /api/v1/health`:** verifica conectividade com SQLite, variáveis obrigatórias e status dos serviços MCP configurados.
* **Fail-Fast Boot (`config.py`):** `pydantic-settings` valida `.env` no startup; se faltar chave obrigatória (ex.: `GEMINI_API_KEY`, `AGENCY_SECRET_KEY`), o processo encerra imediatamente antes de abrir porta.
* **Startup Cleanup:** no boot, execuções que tenham ficado em `running` após queda abrupta são marcadas como `interrupted` no SQLite (sem daemon de recovery complexo no MVP 1).

### 4.2 Orquestração LangGraph (`graphs/` + `state/`)

#### Grafo Pai — `AgencyOrchestratorGraph`
Recebe a requisição ou evento e executa `route_intent_node`, despachando para um dos subgrafos ativos conforme o perfil/etapa.

#### Subgrafo 1 — `AgentLoopGraph` (MVP 1 — O Coração ReAct)
Substitui o runner monolítico legado por um ciclo explícito de 4 nós:
1. `load_profile`: lê `profiles/pipeline/<agent_id>.yaml`, valida slug contra path traversal e interpola variáveis de contexto.
2. `llm_node`: chama `adapters/llm_gateway.py` passando histórico de mensagens e definições das ferramentas filtradas por `allowed_tools`.
3. `tool_node`: se houver `tool_calls`, executa via `adapters/mcp_hub.py` e devolve a observação (incluindo erros de validação de schema para auto-correção em até 3 tentativas e `stdout`/`stderr` até 128 KB).
4. `save_audit`: quando não há mais `tool_calls`, persiste o resultado final em `AgentRun`/`AuditLog` e encerra (`END`).
* **Teto de segurança:** `recursion_limit = 25` no LangGraph atua como Circuit Breaker determinístico.

#### Subgrafo 2 — `SalesPipelineGraph` (MVP 3 — Comercial & PIX)
Cada etapa reutiliza o `AgentLoopGraph` com perfil e ferramentas específicas:
`Mining (OSINT)` ➔ `Demo Builder` ➔ `◆ interrupt() [João aprova Demo/Copy]` ➔ `Sales (SPIN/Voss)` ➔ `Gate PIX (50% Sinal)`.
* A confirmação do webhook PIX (`sales.payment.confirmed`) libera a entrada na Fábrica.

#### Subgrafo 3 — `DeliveryFactoryGraph` (MVP 4 — Fábrica & Entrega)
`PO + Architect` ➔ `Dev Team` ⇄ `QA + Security (Self-Healing Loop)` ➔ `◆ interrupt() [Homologação + 50% PIX Final]` ➔ `Deploy Produção + Sustaining 90d`.
* Se QA (cobertura < 80% ou falha E2E) ou Security (`get_security_gate_status`) reprovarem, a aresta condicional devolve o diagnóstico estruturado ao `Dev Team`.
* `deploy_production` exige o gate triplo: 100% PIX liquidado + QA verde + Security gate aprovado.

#### Slot V2 / Standby — `DeliberationGraph` (C-Suite)
Especificação preservada em [fase-2-c-suite-governanca.md](file:///home/joao/projetos/the%20agency/docs/fase-2-c-suite-governanca.md). Fica fora do runtime MVP até que o fluxo comercial e a fábrica estejam operando com receita.

#### Checkpointer (`state/checkpointer.py`)
* **MVP:** `AsyncSqliteSaver` gravando checkpoints por `thread_id` no `pipeline.db` (suporta `interrupt()`/`resume()` e inspeção de estado).
* **V2:** migração de configuração para `PostgresSaver` (`:5432`) caso haja alta concorrência de escritas simultâneas.

### 4.3 Adaptadores Plugáveis (`adapters/` — Fora dos Grafos)
* **`llm_gateway.py` (MVP 1):** chama `litellm.acompletion()` diretamente. Em `HTTP 429`, inspeciona `retry-after` (aguarda se ≤ 30s) e dispara fallback imediato (Groq/Claude) quando o erro indicar `insufficient_quota`. Extrai `response._hidden_params["original_response"]` para contagem fiel de tokens.
* **`mcp_hub.py` (MVP 1):** único ponto de saída do Engine para os microsserviços MCP. Conecta via SSE com header `X-Agency-Key`, descobre ferramentas (`tools/list`), filtra estritamente por `allowed_tools` do perfil YAML e despacha `tools/call`.
* **`telemetry.py` + `db/` (MVP 1):** SQLite em **WAL Mode** (`pipeline.db` + Alembic). Grava `AgentRun`, `AuditLog` e `TokenMetric` contendo **apenas quantidades brutas** (`model`, `prompt_tokens`, `completion_tokens`, `cached_tokens`, `timestamp`).
* **`event_bus.py` (MVP 2+):** integração `aio-pika` com RabbitMQ (`:5672`). Opcional no MVP 1; no MVP 2+ assume fila durável (`whatsapp.inbound`, `sales.payment.confirmed`), controle real de concorrência via `prefetch_count`, `ack/nack` e Dead-Letter Exchange (DLX).

---

## 5. Camada 3 — Catálogo dos Microsserviços MCP Desacoplados

Todos os serviços abaixo já existem em [services/](file:///home/joao/projetos/the%20agency/services), compartilham autenticação e AMQP via [services/common](file:///home/joao/projetos/the%20agency/services/common) e operam atrás de `X-Agency-Key`.

| Microsserviço | Pasta | Porta | Entra em | Ferramentas MCP Expostas (`tools/list`) |
| :--- | :--- | :---: | :---: | :--- |
| **Workspace Sandbox** | `services/sandbox` | `:3010` | **MVP 1** | `read_file`, `write_file`, `patch_file`, `list_directory`, `run_terminal_command` |
| **Telegram Gateway** | `services/telegram` | `:3008` | **MVP 2** | `send_telegram_alert`, `request_owner_approval` |
| **Ingress Guardrail** | `services/guardrail` | `:3007` | **MVP 2** | `inspect_content`, `transcribe_audio` |
| **WhatsApp Gateway** | `services/whatsapp` | `:3005` | **MVP 2** | `send_whatsapp_message`, `send_whatsapp_media`, `check_whatsapp_numbers`, `get_whatsapp_session_status` |
| **OSINT Scraper** | `services/scraper` | `:3009` | **MVP 3** | `search_web`, `fetch_page_markdown`, `scrape_google_maps`, `enrich_lead_profile`, `deep_research`, `scrape_social_profile` |
| **Browser Playwright** | `services/browser` | `:3014` | **MVP 3/4** | `browser_screenshot`, `browser_inspect_console`, `browser_interact`, `browser_run_e2e_tests` |
| **Cloud & Deploy** | `services/deploy` | `:3012` | **MVP 3/4** | `deploy_preview_demo`, `deploy_production`, `get_deployment_status`, `provision_database`, `set_project_env_vars` |
| **Payment PIX** | `services/payment` | `:3006` | **MVP 3** | `create_pix_charge`, `check_pix_status`, `get_account_balance`, `get_billing_metrics` |
| **Knowledge & CRAG** | `services/memory` | `:3013` | **MVP 3/4** | `recall`, `remember`, `forget`, `ingest_document`, `get_project_context` |
| **Git & GitHub VCS** | `services/git` | `:3011` | **MVP 4** | `git_init_repository`, `git_create_branch`, `git_commit`, `git_get_diff`, `git_get_status`, `github_create_repo`, `github_push`, `github_create_pull_request` |
| **Security & Quality** | `services/security` | `:3015` | **MVP 4** | `run_sonarqube_scan`, `scan_secrets`, `scan_sast_semgrep`, `scan_dependencies`, `run_dast_scan`, `get_security_gate_status` |

**Infraestrutura de Apoio (`docker-compose.yml`):**
* **RabbitMQ (`:5672` / UI `:15672`):** mensageria assíncrona e DLX (MVP 2+).
* **Qdrant (`:6333`):** banco vetorial para o `services/memory` (MVP 3/4).
* **SearXNG (`:8888`):** meta-busca para `services/scraper` e fallback CRAG (MVP 3).
* **PostgreSQL 15 (`:5432`) & SonarQube (`:9000`):** qualidade estática (MVP 4) e checkpointer escalável (V2).
* **Grafana (`:3001`) + Loki (`:3100`) + Promtail:** observabilidade centralizada de logs JSON (MVP 4).

---

## 6. Roteiro de Construção Incremental (Critérios de Pronto)

| Etapa | Escopo Mínimo a Construir / Plugar | Critério de Pronto (Validação Ponta a Ponta) |
| :--- | :--- | :--- |
| **MVP 1: Núcleo Mínimo** | `config.py`, `api/router.py`, `api/auth.py`, `AgentLoopGraph`, `llm_gateway.py`, `mcp_hub.py`, `telemetry.py`, `AsyncSqliteSaver` + `Sandbox (:3010)` | Um `POST /api/v1/run` faz 1 agente ler/editar um arquivo e executar comando em Docker via MCP, gravando resultado e tokens brutos no SQLite. |
| **MVP 2: João & Borda Segura** | `Telegram (:3008)` (`interrupt()`/`resume`), `config/pricing.yaml`, `Guardrail (:3007)`, `WhatsApp (:3005)`, `RabbitMQ (:5672)` + `event_bus.py` | Mensagem chega no WhatsApp, é filtrada pelo Guardrail, entra no Engine via RabbitMQ e dispara pedido de aprovação interativo no Telegram. |
| **MVP 3: Comercial & PIX** | `SalesPipelineGraph` + `Scraper (:3009)`, `Browser (:3014)`, `Deploy Preview (:3012)`, `Payment PIX (:3006)`, `Memory CRAG (:3013)` | Lead minerado recebe demo hospedada na Vercel após aprovação sua no Telegram, negocia no WhatsApp e gera cobrança PIX com confirmação via webhook. |
| **MVP 4: Fábrica & Entrega** | `DeliveryFactoryGraph` + `Git (:3011)`, `Security (:3015)`, `Grafana/Loki` | Sinal de 50% confirmado aciona criação de repo, código em sandbox, loop automático Dev ⇄ QA/Security até 100% verde, homologação e deploy em produção. |
| **V2: Expansão Pós-MVP** | `api/sse.py`, `Cockpit Web (:3000)`, `DeliberationGraph` (C-Suite), `PostgresSaver (:5432)`, relatórios financeiros USD/BRL | Só inicia após o fluxo MVP 1–4 estar operando e faturando ponta a ponta sem fricção. |

---

## 7. Nota de Evolução Futura: *Code Mode* sobre MCP

No **MVP 1 e MVP 2**, todas as chamadas usam **MCP `tool_call` clássico** dentro do `tool_node` do LangGraph, garantindo transparência linha a linha e interceptação simples de `interrupt()` antes de ações críticas (WhatsApp, PIX, Deploy).  
Caso o **MVP 3 (`Mining Agent`)** apresente consumo excessivo de tokens ao filtrar grandes lotes de dados do `Scraper (:3009)`, um modo pontual de **Code Mode** (execução de script Python em sandbox chamando apenas MCPs de leitura em lote e retornando resumo enxuto) poderá ser adicionado como uma ferramenta isolada, mantendo ações sensíveis fora desse caminho.
