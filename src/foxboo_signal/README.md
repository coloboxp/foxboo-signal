# Source Package

The importable Python package is `foxboo_signal`.

The distribution and console script use the hyphen name `foxboo-signal`, but
Python imports and module paths must use the underscore package name.

Current package layout:

```text
foxboo_signal/
  core/
  llm/
  storage/
  ingest/
  collectors/
  normalize/
  embeddings/
  analytics/
  strategy/
  media/
  mcp_server.py
  cli.py
  dashboard.py
  pipeline.py
```

M00 implements `cli.py`, `mcp_server.py`, `__main__.py`, and version metadata.
M01 adds `core/` and `llm/` runtime plumbing. The current MVP also adds local
SQLite storage, manual imports, safe collector helpers, normalization,
deterministic analytics, graph analysis, scoring, reports, MCP tools, CLI
workflow commands, optional dashboard entrypoint, and media prompt packs.

The LLM provider layer is present, but the MVP workflow does not require an LLM.
