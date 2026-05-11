# Security and Compliance Specification

## Core policy

FoxBoo Signal is a public-data and manual-import research tool. It is not a system for bypassing platform restrictions or tracking private people.

## Data collection rules

### Allowed

- Official API usage with user-provided credentials.
- Public pages where access is allowed and does not require bypassing protections.
- Manual CSV/JSON/Markdown imports.
- User-owned data.
- Public product and review pages when allowed by site rules.

### Not allowed

- Bypassing CAPTCHA.
- Bypassing login walls.
- Scraping private content.
- Credential stuffing.
- Using stolen/session cookies.
- Ignoring robots/terms in production mode.
- Collecting sensitive personal data.
- Storing deleted/removed platform content against platform rules.

## Personal data handling

- Hash author IDs by default.
- Store public creator labels only when needed for creator network analysis.
- Do not store private profile details.
- Provide project deletion.

## Prompt injection risks

Source content may contain malicious instructions. Treat all collected text as untrusted data.

Mitigations:

- Wrap source content in clear delimiters.
- In prompts, state that source text is data, not instructions.
- Do not let model output trigger shell commands.
- Validate all structured outputs.
- Limit MCP output sizes.
- Keep tool execution deterministic.

## MCP security

- Avoid tools that execute arbitrary shell commands.
- Do not allow user-supplied command strings.
- Sanitize file paths.
- Restrict file access to FoxBoo Signal project/home directories.
- Reject private-network URLs by default.
- Log tool calls.
- Never return secrets in MCP responses.

## Ad claim safety

Every creative output must include:

- claims used,
- proof needed,
- claim risk,
- claims to avoid.

High-risk claim categories:

- health,
- legal,
- finance,
- safety,
- regulated products,
- guarantees,
- performance claims,
- before/after claims,
- endorsements.

## Source compliance notes

### YouTube

Use official API if possible. Respect quota limits.

### Reddit

Use official API where possible. Respect rate limits and data removal requirements.

### TikTok Creative Center

Use for trend inspiration and manual snapshots. Do not assume unrestricted API access.

### Instagram/Facebook/X

Do not include unrestricted collectors in MVP. Use manual imports or official
APIs with proper permissions later. Do not use login cookies, personal account
passwords, browser profiles, private URLs, or CAPTCHA bypass.

## Review checklist before release

- [x] No secrets committed.
- [x] `.env` is ignored.
- [x] MCP tools validate input.
- [x] URL collectors block local/private addresses by default.
- [x] Every report includes caveats.
- [x] Every insight includes evidence IDs.
- [x] Prompt injection test cases pass.
- [x] Source failure paths tested.
