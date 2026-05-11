# M00 Repo and Runtime

## Goal

Create a clean Python project that can be implemented module by module.

## Dependencies

None.

## Deliverables

- `pyproject.toml`
- package directory `src/foxboo-signal`
- test directory `tests`
- bootstrap script
- placeholder CLI entrypoint
- placeholder MCP server module
- README updates

## Tasks

1. Create Python package skeleton.
2. Add dependencies in conservative groups: base, dev, collectors, analytics, dashboard, media.
3. Add pytest config.
4. Add `.env.example` and config examples.
5. Add import test.
6. Add `foxboo-signal --version` placeholder.

## Acceptance criteria

- `python -m foxboo-signal` prints help or version.
- `pytest` runs and passes.
- `ruff` or equivalent linter can run if configured.
- No network calls in tests.

## Do not do

- Do not implement collectors yet.
- Do not add paid services.
- Do not require oMLX for tests.
