# Agent Handoff Prompt

Use this when starting a new agent session.

```text
You are implementing FoxBoo Signal from this repo. First read START_HERE_FOR_CODEX.md, docs/02_PRD.md, docs/03_incremental_modules.md, and the module file I name. Do not implement future modules unless needed for the current module's acceptance criteria. Use typed schemas, tests, and local-first design. No unsafe scraping. Every generated insight must trace to evidence IDs.

Current module: [MXX]

Deliver:
1. implementation,
2. tests,
3. docs updates if needed,
4. short summary of changed files,
5. acceptance criteria result.
```
