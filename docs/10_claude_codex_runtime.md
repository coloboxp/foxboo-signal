# Claude Desktop, Claude Code, and Codex Runtime

## Claude Desktop

Claude Desktop can connect to local MCP servers through its config file.

Example config is in:

```text
config/claude_desktop_config.example.json
```

Expected command shape:

```json
{
  "mcpServers": {
    "foxboo-signal": {
      "command": "/ABSOLUTE/PATH/TO/REPO/.venv/bin/python",
      "args": ["-m", "foxboo_signal.mcp_server"],
      "env": {
        "FOXBOO_SIGNAL_HOME": "/ABSOLUTE/PATH/TO/.foxboo-signal",
        "FOXBOO_SIGNAL_LLM_PROVIDER": "omlx_openai",
        "OMLX_OPENAI_BASE_URL": "http://localhost:8000/v1",
        "OMLX_MODEL": "your-local-model"
      }
    }
  }
}
```

## Claude Code

Add the local stdio MCP server from the repo root:

```bash
claude mcp add --transport stdio --scope project foxboo-signal \
  -- ./.venv/bin/python -m foxboo_signal.mcp_server
```

Then inside Claude Code:

```text
/mcp
```

Use `.claude/agents/` for project subagents.

## Codex

Codex can use project-scoped MCP config via `.codex/config.toml`.

Example is in:

```text
config/codex_config.example.toml
```

Codex subagents are defined in:

```text
.codex/agents/
```

## Important agent behavior

- Agents should call the CLI or MCP tools, not hand-edit database files.
- Agents should never pass user input into shell commands unsafely.
- Agents should prefer module-level tests before broad refactors.
- Agents should keep large outputs as files/resources and return short summaries.

## Recommended user prompts

### Claude Desktop

```text
Use FoxBoo Signal. Create a project for [category]. Import these URLs. Run normalization, extraction, topic clustering, scoring, and generate a niche opportunity report with hooks.
```

### Claude Code

```text
Use the FoxBoo Signal module specs. Implement M03 manual ingestion. Use the data_engineer and qa_engineer subagents. Do not modify later modules unless required by M03 acceptance tests.
```

### Codex

```text
Read START_HERE_FOR_CODEX.md and implement M00 only. Use subagents for architecture review and QA. Commit code only after tests pass.
```
