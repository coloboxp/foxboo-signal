# Open Questions

These should not block implementation.

## Product questions

1. What primary niches/categories will the team research first?
2. Source priority is answered for now: Instagram, TikTok, Facebook,
   Twitter/X, then support sources such as YouTube, Reddit, Google Trends,
   product reviews, and competitor sites.
3. Should reports be English-only at first?
4. Does the team need Postgres from day one, or is SQLite/DuckDB enough?
5. Which oMLX model will be the default on the team's Macs?
6. Should author handles be fully hashed always, or kept for public creator research?
7. What ad claim categories are forbidden for the company?

## Engineering decisions

Recommended defaults:

- Python only for MVP.
- SQLite + DuckDB first.
- Streamlit for dashboard.
- FastMCP/Python MCP SDK for server.
- Typer for CLI.
- sentence-transformers fallback for embeddings.

## Deferred decisions

- Team auth.
- Cloud deployment.
- Postgres/pgvector.
- Production UI framework.
- Publishing integrations.
- Paid source APIs.
