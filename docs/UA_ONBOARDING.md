# 🧭 Guia de Onboarding — The Agency

Bem-vindo ao **The Agency**! Este documento foi gerado a partir do Grafo de Conhecimento do projeto (`.ua/knowledge-graph.json`) e serve como guia de integração acelerada para novos desenvolvedores, apresentando a visão de arquitetura, fluxo de controle, pontos críticos e o mapa do código.

---

## 1. Visão Geral do Projeto (Project Overview)

- **Nome:** `the-agency`
- **Descrição:** Software House Autônoma Standalone: sistema com orquestrador central de agentes de IA, topologia de microsserviços orientada a eventos (AMQP/RabbitMQ) e MCP Servers, com interface operacional de comando.
- **Linguagens Principais:** Python (FastAPI/Core), TypeScript/JavaScript (Node.js/Baileys, Next.js), Dockerfile, Shell, YAML, Markdown.
- **Frameworks & Tecnologias:** FastAPI, Docker & Docker Compose, Pydantic, Uvicorn, Next.js, React, Tailwind CSS, RabbitMQ (AMQP), SQLite / PostgreSQL, Qdrant, Playwright, Pytest.
- **Premissa Fundamental:** Operação 100% autônoma dos agentes de IA (C-Suite: CEO, CTO, CRO, COO), com supervisão e comando executivo de João (Chefe).

---

## 2. Camadas Arquiteturais (Architecture Layers)

O sistema é dividido em **6 camadas lógicas estruturadas**:

```mermaid
flowchart TD
    subgraph UI["Painel de Controle"]
        Cockpit["apps/cockpit (Next.js)"]
    end

    subgraph Gateways["Gateways de Comunicação"]
        WA["services/whatsapp (Baileys)"]
        TG["services/telegram (Bot)"]
    end

    subgraph Guardrails["Finanças & Validação"]
        Pay["services/payment (Banco Inter mTLS)"]
        GR["services/guardrail (Groq LPU + Whisper)"]
    end

    subgraph Core["Motor Central de Agentes (Core Engine)"]
        Engine["services/engine (FastAPI :8000)"]
        Runner["Runner & State Machine"]
        Supervisor["Supervisor & Queue"]
    end

    subgraph Tools["MCP Servers & Automação"]
        Sandbox["services/sandbox (Docker)"]
        Browser["services/browser (Playwright)"]
        Memory["services/memory (Qdrant + CRAG)"]
        GitSvc["services/git"]
        DeploySvc["services/deploy"]
        Security["services/security (Scanners)"]
        Scraper["services/scraper"]
    end

    Gateways -->|Mensagens AMQP| GR
    GR -->|Validação Aprovada| Engine
    Engine --> Pay
    Engine --> Tools
    Cockpit -.->|SSE / REST| Engine
```

### 1. Motor Central de Agentes (Core Engine)
- **Escopo:** O cérebro do sistema. Gerencia o ciclo de raciocínio ReAct, filas assíncronas de tarefas, máquina de estados dos agentes, injeção de contexto e supervisão contínua.
- **Arquivos-chave:**
  - `services/engine/src/main.py`: Ponto de entrada do serviço FastAPI e ciclo de vida (lifespan).
  - `services/engine/src/runner/agent_runner.py`: Executor do loop autônomo dos agentes.
  - `services/engine/src/services/supervisor.py`: Supervisor que audita timeouts, alucinações e loops infinitos.
  - `services/engine/src/services/queue.py`: Fila de despacho e priorização de execuções.
  - `services/engine/src/api/router.py`: Rotas de comando, SSE e estado do cluster.

### 2. Gateways de Comunicação
- **Escopo:** Ingress e egress bidirecional para interação com o mundo externo e clientes.
- **Arquivos-chave:**
  - `services/whatsapp/src/index.ts` & `services/whatsapp/src/app.ts`: Conexão ao WhatsApp Web via Baileys.
  - `services/whatsapp/src/amqp/outbound_consumer.ts`: Consumidor AMQP para envio de mensagens com delay humanizado.
  - `services/telegram/src/main.py`: Gateway Telegram para alertas e canal secundário.

### 3. MCP Servers & Ferramentas de Automação
- **Escopo:** Conjunto de servidores compatíveis com o Model Context Protocol (MCP) que fornecem aos agentes acesso seguro a ferramentas de execução.
- **Serviços principais:**
  - `services/sandbox`: Execução isolada em containers Docker e manipulação de arquivos do cliente.
  - `services/browser`: Automação headless via Playwright para pesquisas e navegação web.
  - `services/memory`: Recuperação de conhecimento híbrido (Qdrant vetorial + CRAG).
  - `services/security`: Scanners estáticos e dinâmicos (Semgrep, Gitleaks, Nuclei, SonarQube).
  - `services/git` & `services/deploy`: Automação de commits, PRs e deploy (Vercel/Supabase).

### 4. Finanças & Guardrails
- **Escopo:** Proteção do pipeline contra injeção de prompt e gerenciamento de transações financeiras reais.
- **Arquivos-chave:**
  - `services/guardrail/src/services/llama_guard.py`: Triagem de prompts maliciosos via Groq LPU.
  - `services/guardrail/src/services/whisper.py`: Transcrição de áudios recebidos antes do processamento.
  - `services/payment/src/inter_client.py`: Integração mTLS com API Pix/Boleto do Banco Inter.

### 5. Conhecimento & Especificações (Knowledge-as-Code)
- **Escopo:** Diretrizes canônicas, playbooks operacionais de desenvolvimento, vendas e C-Suite.
- **Diretórios principais:** `knowledge/` e `docs/`.

### 6. Infraestrutura & Configurações
- **Escopo:** Orquestração do cluster via Docker Compose, redes isoladas, Nginx/Traefik e observabilidade (Prometheus, Loki, Promtail, Grafana).
- **Arquivos-chave:** `docker-compose.yml`, `config/`, `certs/`.

---

## 3. Conceitos e Padrões-Chave (Key Concepts)

1. **AMQP Event-Driven:** A comunicação inter-serviços não é síncrona/bloqueante. Mensagens brutas de WhatsApp/Telegram são publicadas no RabbitMQ, passam pelos guardrails e são ingeridas pelo Engine de forma desacoplada.
2. **Isolamento em Sandbox Docker:** Nenhum código gerado por agentes é executado no host da agência. Todo código roda em containers descartáveis via MCP `services/sandbox`.
3. **mTLS com Banco Inter:** O gateway de pagamentos opera com certificados criptográficos mTLS rigorosos (`certs/inter/`) monitorados ativamente por `cert_monitor.py`.
4. **Knowledge-as-Code:** O comportamento e tom dos agentes não estão codificados em strings soltas; residem em arquivos markdown na pasta `knowledge/` e são recuperados dinamicamente via vetorização.

---

## 4. Tour Guiado de Aprendizado (Guided Tour)

Recomendamos que você explore o código na seguinte ordem:

```mermaid
flowchart LR
    Step1["1. Visão Geral\nREADME.md"] --> Step2["2. Motor Central\nengine/src/main.py"]
    Step2 --> Step3["3. Gateways\nwhatsapp & telegram"]
    Step3 --> Step4["4. Validação\npayment & guardrail"]
    Step4 --> Step5["5. Ferramentas\nsandbox, browser, memory"]
    Step5 --> Step6["6. Playbooks\nknowledge/"]
```

1. **Passo 1 — Visão Geral:** Leia o [README.md](file:///home/joao/projetos/the%20agency/README.md) e [docker-compose.yml](file:///home/joao/projetos/the%20agency/docker-compose.yml) para entender os containers e portas.
2. **Passo 2 — Motor Central (Engine):** Examine [services/engine/src/main.py](file:///home/joao/projetos/the%20agency/services/engine/src/main.py), o runner [agent_runner.py](file:///home/joao/projetos/the%20agency/services/engine/src/runner/agent_runner.py) e o supervisor [supervisor.py](file:///home/joao/projetos/the%20agency/services/engine/src/services/supervisor.py).
3. **Passo 3 — Gateways de Entrada:** Veja como o WhatsApp Baileys inicializa em [services/whatsapp/src/app.ts](file:///home/joao/projetos/the%20agency/services/whatsapp/src/app.ts) e despacha eventos AMQP.
4. **Passo 4 — Finanças e Guardrails:** Veja a triagem de segurança em [services/guardrail/src/services/llama_guard.py](file:///home/joao/projetos/the%20agency/services/guardrail/src/services/llama_guard.py) e a emissão de cobranças em [services/payment/src/inter_client.py](file:///home/joao/projetos/the%20agency/services/payment/src/inter_client.py).
5. **Passo 5 — Ferramentas MCP:** Entenda como a sandbox Docker isola os clientes em [services/sandbox/src/main.py](file:///home/joao/projetos/the%20agency/services/sandbox/src/main.py) e a memória em [services/memory/src/main.py](file:///home/joao/projetos/the%20agency/services/memory/src/main.py).
6. **Passo 6 — Playbooks Operacionais:** Leia os playbooks em [knowledge/](file:///home/joao/projetos/the%20agency/knowledge/) que regem as decisões autônomas.

---

## 5. Áreas de Alta Complexidade (Complexity Hotspots)

Estes arquivos concentram regras densas, manipulação de estado crítico ou validações de segurança. **Aproxime-se com cuidado e execute a suite de testes antes e depois de alterá-los:**

| Arquivo | Complexidade | Por que é crítico? |
|---|---|---|
| `services/engine/src/runner/agent_runner.py` | **Complex** | Loop principal de execução de raciocínio, consumo de tokens, injeção de prompt e chamada de ferramentas. |
| `services/engine/src/services/supervisor.py` | **Complex** | Máquina de supervisão que previne loops infinitos e gerencia desvios operacionais. |
| `services/engine/src/api/router.py` | **Complex** | Hub central de rotas de controle, subscrição SSE e endpoints de comando. |
| `services/payment/src/inter_client.py` | **Complex** | Assinatura mTLS, geração de Pix CobV e autenticação OAuth2 do Banco Inter. |
| `services/engine/src/config.py` | **Complex** | Validação Pydantic de todas as variáveis de ambiente e chaves da infraestrutura. |
| `services/whatsapp/src/humanizer.ts` | **Moderate** | Delay de digitação e jitter para prevenção de banimento no WhatsApp. |

---

## 6. Primeiros Passos para Desenvolver

1. **Subir os serviços essenciais locais:**
   ```bash
   docker compose up -d rabbitmq qdrant
   ```
2. **Ambiente Python (Engine):**
   ```bash
   cd services/engine
   python3 -m venv env && source env/bin/activate
   pip install -r requirements.txt
   pytest
   ```
3. **Ambiente Node (WhatsApp Gateway):**
   ```bash
   cd services/whatsapp
   npm install
   npm run build
   ```
4. **Consultar o Grafo Interativo:**
   Execute `/understand-dashboard` no terminal para navegar visualmente pelas conexões e arquivos.
