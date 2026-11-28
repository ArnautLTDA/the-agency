# The Agency Engine (v0.2 - Modular LangGraph Core)

Núcleo enxuto e modular do orquestrador de agentes, seguindo a arquitetura documentada em:
- `docs/arquitetura-refatoracao-mvp-langgraph.md`
- `docs/diagrams/arquitetura-refatoracao-langgraph.excalidraw`

## Estrutura
- `src/api/`: Borda HTTP FastAPI (`router.py`, `auth.py`)
- `src/graphs/`: Grafos e subgrafos LangGraph (`orchestrator.py`, `agent_loop.py`, `sales_pipeline.py`, `delivery_factory.py`)
- `src/state/`: Schemas tipados e checkpointer (`schemas.py`, `checkpointer.py`)
- `src/adapters/`: Adaptadores plugáveis fora dos grafos (`llm_gateway.py`, `mcp_hub.py`, `telemetry.py`, `event_bus.py`)
- `config/`: Tabela simples de preços do MVP (`pricing.yaml`) e perfis YAML (`profiles/pipeline/`)
