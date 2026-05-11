# Observability and Runbooks

## Logging

Use structured logs.

Required fields:

```text
timestamp
level
project_id
job_id
module
event
message
metadata
```

## Metrics

Track:

- jobs started/completed/failed,
- source fetch counts,
- source failure counts,
- raw item count,
- content item count,
- duplicate count,
- insight count,
- report count,
- LLM calls,
- LLM validation failures,
- average job duration.

## Job states

```text
queued
running
succeeded
failed
cancelled
partial_success
```

## Common runbooks

### oMLX not running

Symptoms:

- LLM provider unavailable.
- MCP extraction tools fail.

Actions:

1. Check oMLX app/server is running.
2. Verify base URL in `.env`.
3. Run CLI health check.
4. Switch to fake provider for tests.

### Source API rate limited

Symptoms:

- YouTube/Reddit collector fails or partial results.

Actions:

1. Record source failure.
2. Continue other sources.
3. Add caveat to report.
4. Retry later if allowed.

### Invalid LLM JSON

Symptoms:

- extraction schema validation fails.

Actions:

1. Run repair attempt.
2. If still invalid, store validation error.
3. Use deterministic fallback if available.
4. Add warning to job output.

### Report missing evidence

Symptoms:

- insight without evidence IDs.

Actions:

1. Block report generation for that insight.
2. Mark insight as invalid.
3. Re-run extraction with stricter prompt.

## Health command

CLI should implement:

```bash
foxboo-signal health
```

Output:

- database path/status,
- oMLX status,
- configured sources,
- package version,
- data directory.
