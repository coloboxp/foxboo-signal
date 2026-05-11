# M01 Core Config and LLM Provider

## Goal

Implement settings, paths, logging, and LLM provider abstraction for oMLX/local inference.

## Deliverables

- Settings model.
- `FoxBoo SignalPaths` helper.
- structured logging setup.
- `LLMProvider` interface.
- oMLX OpenAI-compatible provider.
- oMLX Anthropic-compatible provider if simple.
- fake provider for tests.
- JSON schema validation helper.

## Tasks

1. Load `.env` and optional `~/.foxboo-signal/config.toml`.
2. Support `FOXBOO_SIGNAL_HOME`.
3. Implement HTTP client with timeouts.
4. Implement `generate_text`.
5. Implement `generate_json` with validation.
6. Implement repair attempt for invalid JSON.
7. Implement fake provider.
8. Write tests.

## Acceptance criteria

- Settings load from env.
- Fake provider passes tests.
- JSON validation rejects invalid output.
- Live oMLX test is optional/skipped unless env var is set.

## Risks

Local models may return malformed JSON. Keep repair and fallback paths.
