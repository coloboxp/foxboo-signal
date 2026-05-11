# Mac and oMLX Runtime Specification

## Goal

Run FoxBoo Signal locally on Apple Silicon Mac with oMLX as the preferred LLM server.

## Environment assumptions

- macOS 15+ recommended for oMLX.
- Apple Silicon required for oMLX.
- Python 3.11+ recommended for FoxBoo Signal.
- `uv` recommended for Python environment management.

## oMLX endpoints

FoxBoo Signal must support two provider modes:

### OpenAI-compatible mode

Environment:

```bash
FOXBOO_SIGNAL_LLM_PROVIDER=omlx_openai
OMLX_OPENAI_BASE_URL=http://localhost:8000/v1
OMLX_MODEL=qwen-or-other-mlx-model
```

Expected API shape:

```text
POST /v1/chat/completions
POST /v1/embeddings, if embedding model is served
```

### Anthropic-compatible mode

Environment:

```bash
FOXBOO_SIGNAL_LLM_PROVIDER=omlx_anthropic
OMLX_ANTHROPIC_BASE_URL=http://localhost:8000
OMLX_MODEL=qwen-or-other-mlx-model
```

Expected API shape:

```text
POST /v1/messages
```

Implementation must not hardcode one mode. Use provider abstraction.

## Provider abstraction

Required interface:

```python
class LLMProvider:
    def generate_text(self, messages, *, temperature=0.2, max_tokens=2000) -> str: ...
    def generate_json(self, messages, schema, *, temperature=0.1, max_tokens=2000) -> dict: ...
    def embed(self, texts: list[str]) -> list[list[float]]: ...
```

The non-LLM MVP uses deterministic local hash embeddings with no model download.
If an oMLX embedding endpoint or sentence-transformers model is added later, keep
that path optional and mark live/model-download tests as integration tests.

## Structured output strategy

Local models may produce invalid JSON. The implementation must:

1. Ask for strict JSON only.
2. Parse JSON.
3. Validate against schema.
4. If invalid, run one repair attempt.
5. If still invalid, store failure and use deterministic fallback when possible.

## Recommended local model profiles

This spec does not pin a model. The user should be able to configure models.

Suggested classes:

- small fast model for extraction and reports,
- embedding model for semantic search,
- optional larger model for final creative/report generation.

## Offline behavior

After models and dependencies are installed, FoxBoo Signal should run offline for:

- manual imports,
- normalization,
- extraction using local model,
- reporting,
- dashboard browsing.

External source collection naturally requires network access.

## Config files

Use:

```text
.env
~/.foxboo-signal/config.toml
```

Project-level `.env` is allowed for development but must not be committed with secrets.

The repo includes `config/config.example.toml` as the template for the local
TOML file. Environment variables have higher priority than the TOML file.

## Failure modes

If oMLX is not running:

- CLI should show a clear error.
- MCP tools should return `ok=false` with code `LLM_PROVIDER_UNAVAILABLE`.
- deterministic tests should still pass using fake provider.
