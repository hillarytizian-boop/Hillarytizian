# SIS-12 — Synthetic Intelligence Swarm

A **work-in-progress foundation**, not a production-ready trading system. Twelve distinct LLM-backed roles participate in bounded investigations, independent critique, optional strategy revision and synthesis. No order execution exists. Every synthesized action is deterministically ABSTAIN because risk authorization and validated historical reliability are not integrated. Raw model confidence is explicitly uncalibrated.

## Quick start

Python 3.11+ required. Configure a provider and a model that you have verified exists on that provider; no model identifier is assumed. `AGENT_01` through `AGENT_12` can override `PROVIDER`, `MODEL`, `BASE_URL`, `API_KEY`, `TIMEOUT` and `RETRIES`. The default OpenAI-compatible endpoint supports DeepSeek, Ollama and vLLM; Anthropic and Gemini have dedicated HTTP formats. Model discovery, fallback, provider cost accounting and live health probing are not yet implemented. The API does not report provider connectivity merely because a key exists.

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export SIS_API_KEY='a-long-random-secret'
export DEFAULT_PROVIDER=openai DEFAULT_MODEL='your-available-model' OPENAI_API_KEY='your-key'
uvicorn sis12.api:app --host 0.0.0.0 --port 8000
```

Open `/` for the operational view or `/docs` for OpenAPI. Set environment variables directly or use a secrets manager: `.env.example` is a reference and is **not** automatically loaded. Never commit credentials. For PostgreSQL, set `DATABASE_URL=postgresql+psycopg://...`. SQLite is for local single-process development. Compose starts PostgreSQL and the API; provide `POSTGRES_PASSWORD`, `SIS_API_KEY` and provider configuration in the environment. Additional agent/provider variables must be explicitly passed into the Compose service. Railway can use the included Dockerfile; provision PostgreSQL, configure secrets and use a single instance.

## API usage

All `/api/v1` REST routes require `X-API-Key`; missing server key yields 503. `POST /api/v1/tasks` takes `objective`, optional `evidence` (`id`, `content`, `source`), optional `specialists`, `deadline_seconds` and `idempotency_key`. If specialists are omitted the orchestrator model selects from an allowlist. Poll `/api/v1/tasks/{id}` for outputs, messages and events. WebSocket `/api/v1/events` requires sending the API key as its first text frame within five seconds; events are live only, not replayed. The task endpoint returns persisted events. `/api/v1/agents/{id}/run` executes a role independently. The backtest endpoint summarizes **user-supplied simulated returns**, not historical replay or actual trades.

## Architecture & safety

See [architecture](docs/architecture.md) and [integration](docs/integration.md). Evidence and agent responses are untrusted input, separated from system instructions; this is a best-effort prompt boundary, not a guarantee against injection. Evidence IDs are checked for membership, not independently verified. No agent has arbitrary tool execution or permission to change settings. Stored outputs are concise summaries rather than chain-of-thought. A single shared API key currently grants access to all records; this is **not multi-tenant isolation or RBAC**. Deploy behind TLS and a trusted access gateway. Do not use for sensitive multi-user workloads.

## Tests

`pytest -q` uses deterministic fake HTTP/model responses and SQLite; it does not prove a provider, PostgreSQL, Docker, Kronos or live trading works. Live inference requires your own configured credentials and an authorized network connection. No provider key was available in the build environment.
