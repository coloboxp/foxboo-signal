# Claude Code Commands

From the repo root after implementation:

```bash
claude mcp add --transport stdio --scope project foxboo-signal \
  -- ./.venv/bin/python -m foxboo_signal.mcp_server
```

Check status inside Claude Code:

```text
/mcp
```

Run with project subagents:

```bash
claude
```

Then ask:

```text
Use the data_engineer and qa_engineer subagents. Implement M03 manual ingestion. Read the module spec first. Run tests before finishing.
```
