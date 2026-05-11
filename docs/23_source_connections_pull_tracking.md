# Source Connections And Pull Tracking

This note tracks the dashboard login and pull work. It is for maintainers, so
the wording is direct and practical.

## Implemented

- Source priority and setup metadata stay in `config/social_sources.example.toml`.
- The dashboard shows redacted source status and can save allowlisted official
  API settings to local `.env`.
- The dashboard shows redacted paid provider status and can save allowlisted
  provider API settings, endpoint templates, and tenant path parameters to
  local `.env`.
- MCP exposes redacted source readiness through `list_source_connections` and
  `test_source_connection`.
- Dashboard, CLI, and MCP source pulls use the same job-backed social collector
  service.
- Every source pull attempt creates a job with status, progress, ETA, resumable
  flag, input summary, output summary, and last cursor.
- Source snapshots keep resume cursors in storage, but dashboard and MCP
  resource views expose only cursor presence and a short fingerprint.
- Source and provider pull results also expose cursor presence and fingerprints,
  not raw provider cursor strings.
- Missing credentials or disabled feature flags stop before network access and
  return a clear warning.
- Live pulls require the exact feature flag for the collector, not just any flag
  on the source. For example, Facebook Graph requires
  `FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH`, not the guarded Content Library flag.
- Secret-shaped query, cursor, and source parameter values are rejected before
  network access, and job status output redacts historical secret-shaped inputs.
- Instagram, TikTok Research API, Facebook, X, YouTube, Reddit, and Google
  Trends have collector entrypoints behind approved credentials and source
  flags.
- Meta Content Library is a registered MCP contract, but it is guarded until the
  approved endpoint adapter exists.
- Tests use mocked clients and do not call live social networks.
- Public webpage pulls validate DNS before fetch, connect to the prevalidated
  public IP with HTTPS SNI, keep redirects off, and validate the response URL
  again before storing content.

## Still Not Allowed

- Social-network usernames and passwords.
- Login cookies, session tokens, browser profiles, CAPTCHA solvers, device IDs,
  private profile URLs, or private group URLs.
- MCP tool inputs that contain raw API tokens or secrets.
- Paid provider tokens in MCP tool inputs. Provider credentials are configured
  locally through `.env` or the local dashboard settings form.
- Unofficial scraping libraries for Instagram, TikTok, Facebook, or X.

## Next UI Work

- Add filters for platform, source, content type, insight type, claim risk, and
  date.
- Add richer graph visualization and export controls.
- Add dashboard screenshots and a manual smoke note once the UI settles.
- Add provider-specific OAuth callback helpers only if a source really needs
  them. Keep the current API-token setup path as the default local path.
