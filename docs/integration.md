# External application integration

An authorized client submits an objective with evidence IDs and polls the task endpoint or subscribes to live events. Treat every model output as untrusted. The task's final `action` is always ABSTAIN; `model_synthesis.recommendation` is informational only. No broker APIs, financial orders, or execution credentials are exposed by SIS-12. A future trading integration must independently verify identity, evidence freshness, deterministic risk limits, duplicate protection, and explicit external authorization before any action. Do not treat simulated backtests as live results.

A forecasting service can be integrated through `sis12.tools.kronos_forecast` using `KRONOS_URL`. It must expose the documented service contract; this project does not install or download a Kronos model and does not assert compatibility with any particular upstream package or model. The adapter is currently a standalone helper, not automatically invoked by agents.
