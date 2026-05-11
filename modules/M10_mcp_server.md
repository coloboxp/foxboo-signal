# M10 MCP Server

## Goal

Expose FoxBoo Signal to Claude Desktop, Claude Code, Codex, and MCP-compatible clients.

## Deliverables

- stdio MCP server.
- tools from `contracts/mcp_tools.json`.
- resources.
- prompts.
- config examples.
- MCP contract tests.

## Tasks

1. Choose Python MCP SDK/FastMCP implementation.
2. Register tools.
3. Map each tool to application service functions.
4. Register resources.
5. Register prompts.
6. Add bounded output handling.
7. Add tool input validation.
8. Add tests.

## Acceptance criteria

- server starts over stdio.
- tools list succeeds.
- core tools can run against temp DB.
- Claude Desktop config example works after path replacement.
