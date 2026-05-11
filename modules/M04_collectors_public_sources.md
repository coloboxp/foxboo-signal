# M04 Public Source Collectors

## Goal

Collect public/allowed data from selected sources.

## Deliverables

- URL safety validator.
- rate limiter.
- collector base class.
- webpage/product collector.
- YouTube API collector.
- Reddit API collector.
- Google Trends/manual trend collector.
- TikTok Creative Center snapshot importer.

## Source policy

Prefer official APIs. When a source lacks a free unrestricted API, use manual imports or public pages only when allowed. Never bypass protections.

## Tasks

1. Implement URL validation blocking local/private IPs.
2. Implement source config and enable/disable.
3. Implement public webpage fetcher with safe headers and timeout.
4. Implement product page extraction heuristic.
5. Implement YouTube collector if API key exists.
6. Implement Reddit collector if credentials exist.
7. Implement Google Trends data import/collector with caveats.
8. Implement TikTok snapshot import, not unrestricted scraping.
9. Add tests using mocked HTTP.

## Acceptance criteria

- Collectors can be disabled.
- Missing credentials produce warning, not crash.
- Source failures are stored.
- Private network URLs are rejected.
- Tests do not call real external services.
