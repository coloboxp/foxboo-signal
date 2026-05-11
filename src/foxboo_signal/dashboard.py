"""Local Streamlit dashboard entrypoint."""

from __future__ import annotations

import hashlib
from collections import Counter
from contextlib import nullcontext
from html import escape
from pathlib import Path
from typing import Any

from foxboo_signal.collectors.providers import (
    ProviderPullRequest,
    collect_provider_signals,
    provider_connection_rows,
    save_provider_settings,
)
from foxboo_signal.collectors.social import SocialPullRequest, pull_social_source
from foxboo_signal.pipeline import open_repository
from foxboo_signal.pipeline import run_analysis
from foxboo_signal.scheduler import create_viral_schedule, run_due_viral_schedules
from foxboo_signal.sources import (
    SourceConnection,
    connection_rows,
    save_source_settings,
    source_connections,
    source_writable_keys,
)
from foxboo_signal.sources.secrets import load_local_env
from foxboo_signal.storage.models import (
    ContentItem,
    Insight,
    Job,
    OriginCandidate,
    Project,
    Report,
    Score,
    Source,
    SourceSnapshot,
    Topic,
    TrendCandidate,
    TrendObservation,
    ViralSchedule,
    Watchlist,
)


def main(db_path: str | Path | None = None) -> None:
    """Run a local dashboard when Streamlit is installed."""
    try:
        import streamlit as st
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise SystemExit("Install the dashboard extra with: pip install -e '.[dashboard]'") from exc

    repo = open_repository(db_path)
    st.set_page_config(page_title="FoxBoo Signal", layout="wide")
    st.title("FoxBoo Signal")
    st.caption("Evidence-first signal workspace for ingested, processed, and scored data.")
    connections = source_connections()
    provider_rows = provider_connection_rows(load_local_env())
    projects = repo.list_projects()
    if not projects:
        _render_connections(st, connections)
        _render_provider_adapters(st, provider_rows)
        _render_project_create(st, repo)
        st.info("No projects yet. Create one with the CLI or MCP.")
        return

    _render_project_create(st, repo)
    project = st.selectbox("Project", projects, format_func=lambda item: item.name)
    counts = repo.project_counts(project.id)
    sources = repo.list_sources(project.id)
    items = repo.list_content_items(project.id)
    insights = repo.list_insights(project.id)
    topics = repo.list_topics(project.id)
    scores = repo.list_scores(project.id)
    reports = repo.list_reports(project.id)
    jobs = repo.list_jobs(project.id)
    graph_nodes = repo.list_graph_nodes(project.id)
    graph_edges = repo.list_graph_edges(project.id)
    trend_candidates = repo.list_trend_candidates(project.id)
    trend_observations = repo.list_trend_observations(project.id)
    origin_candidates = repo.list_origin_candidates(project.id)
    watchlists = repo.list_watchlists(project.id)
    source_snapshots = repo.list_source_snapshots(project.id)
    viral_schedules = repo.list_viral_schedules(project.id)
    filters = _render_project_filters(st, sources, items, insights)
    filtered_items = _filter_content_items(items, filters)
    filtered_insights = _filter_insights(insights, filtered_items, filters)

    _render_metric_strip(st, counts, reports=reports, jobs=jobs)

    tabs = st.tabs(
        [
            "Connections",
            "Pull Data",
            "Overview",
            "Viral Radar",
            "Sources",
            "Content",
            "Insights",
            "Topics",
            "Scores",
            "Reports",
            "Graph",
        ]
    )
    with tabs[0]:
        _render_connections(st, connections)
        _render_provider_adapters(st, provider_rows)
    with tabs[1]:
        _render_pull_data(st, repo, project, connections, provider_rows)
    with tabs[2]:
        _render_overview(st, project, counts, sources, filtered_items, filtered_insights, topics, scores, reports, jobs)
    with tabs[3]:
        _render_viral_radar(
            st,
            repo,
            project,
            trend_candidates,
            trend_observations,
            origin_candidates,
            scores,
            jobs,
            watchlists,
            source_snapshots,
            viral_schedules,
        )
    with tabs[4]:
        _render_sources(st, sources, filtered_items)
    with tabs[5]:
        _render_content(st, filtered_items)
    with tabs[6]:
        _render_insights(st, filtered_insights, filtered_items)
    with tabs[7]:
        _render_topics(st, topics, items)
    with tabs[8]:
        _render_scores(st, scores)
    with tabs[9]:
        _render_reports(st, reports)
    with tabs[10]:
        _render_graph(st, graph_nodes, graph_edges)


def _render_metric_strip(st: Any, counts: dict[str, int], *, reports: list[Report], jobs: list[Job]) -> None:
    columns = st.columns(6)
    metrics = [
        ("Sources", counts.get("sources", 0)),
        ("Items", counts.get("content_items", 0)),
        ("Insights", counts.get("insights", 0)),
        ("Topics", counts.get("topics", 0)),
        ("Scores", counts.get("scores", 0)),
        ("Reports", len(reports)),
    ]
    for column, (label, value) in zip(columns, metrics):
        column.metric(label, value)
    if jobs:
        latest = jobs[0]
        st.caption(f"Latest job: {latest.job_type} / {latest.status} / {latest.message or 'no message'}")


def _render_project_create(st: Any, repo: Any) -> None:
    with st.expander("Create Project"):
        name = st.text_input("New project name", value="")
        category = st.text_input("New project category", value="")
        country = st.text_input("New project country", value="")
        audience = st.text_input("New target audience", value="")
        if st.button("Create Project") and name.strip():
            project = repo.create_project(
                name.strip(),
                category=category or None,
                country=country or None,
                target_audience=audience or None,
            )
            st.success(f"Created project: {project.name}")


def _render_project_filters(
    st: Any,
    sources: list[Source],
    items: list[ContentItem],
    insights: list[Insight],
) -> dict[str, str]:
    st.subheader("Filters")
    source_names = ["All sources"] + [source.name for source in sources]
    platforms = ["All platforms"] + _ordered_unique(
        sorted(str(item.platform) for item in items if item.platform)
    )
    content_types = ["All content types"] + _ordered_unique(
        sorted(str(item.content_type) for item in items if item.content_type)
    )
    insight_types = ["All insight types"] + _ordered_unique(
        sorted(str(insight.insight_type) for insight in insights if insight.insight_type)
    )
    claim_risks = ["All claim risks"] + _ordered_unique(
        sorted(str(insight.claim_risk) for insight in insights if insight.claim_risk)
    )
    columns = st.columns(6)
    source_name = columns[0].selectbox("Source filter", source_names)
    platform = columns[1].selectbox("Platform filter", platforms)
    content_type = columns[2].selectbox("Content type filter", content_types)
    insight_type = columns[3].selectbox("Insight type filter", insight_types)
    claim_risk = columns[4].selectbox("Claim risk filter", claim_risks)
    query = columns[5].text_input("Text filter", value="")
    source_lookup = {source.name: source.id for source in sources}
    return {
        "source_id": source_lookup.get(source_name, ""),
        "platform": "" if platform == "All platforms" else platform,
        "content_type": "" if content_type == "All content types" else content_type,
        "insight_type": "" if insight_type == "All insight types" else insight_type,
        "claim_risk": "" if claim_risk == "All claim risks" else claim_risk,
        "query": query.strip().lower(),
    }


def _filter_content_items(items: list[ContentItem], filters: dict[str, str]) -> list[ContentItem]:
    result = items
    if filters.get("source_id"):
        result = [item for item in result if item.source_id == filters["source_id"]]
    if filters.get("platform"):
        result = [item for item in result if item.platform == filters["platform"]]
    if filters.get("content_type"):
        result = [item for item in result if item.content_type == filters["content_type"]]
    if filters.get("query"):
        query = filters["query"]
        result = [
            item
            for item in result
            if query in (item.title or "").lower() or query in item.body_text.lower()
        ]
    return result


def _filter_insights(
    insights: list[Insight],
    items: list[ContentItem],
    filters: dict[str, str],
) -> list[Insight]:
    item_ids = {item.id for item in items}
    content_filter_active = any(filters.get(key) for key in ("source_id", "platform", "content_type", "query"))
    result = insights
    if item_ids:
        result = [
            insight
            for insight in result
            if not insight.evidence_item_ids or any(item_id in item_ids for item_id in insight.evidence_item_ids)
        ]
    elif content_filter_active:
        result = []
    if filters.get("insight_type"):
        result = [insight for insight in result if insight.insight_type == filters["insight_type"]]
    if filters.get("claim_risk"):
        result = [insight for insight in result if insight.claim_risk == filters["claim_risk"]]
    return result


def _render_overview(
    st: Any,
    project: Project,
    counts: dict[str, int],
    sources: list[Source],
    items: list[ContentItem],
    insights: list[Insight],
    topics: list[Topic],
    scores: list[Score],
    reports: list[Report],
    jobs: list[Job],
) -> None:
    st.subheader("Project Overview")
    st.json(
        {
            "id": project.id,
            "name": project.name,
            "category": project.category,
            "country": project.country,
            "target_audience": project.target_audience,
            "updated_at": project.updated_at,
        }
    )
    st.write("Pipeline counts")
    st.dataframe([{"stage": key, "count": value} for key, value in counts.items()])
    st.write("Source mix")
    st.dataframe(_counter_rows(_count_by(sources, "type"), label="source_type"))
    st.write("Platform mix")
    st.dataframe(_counter_rows(_count_by(items, "platform"), label="platform"))
    st.write("Insight mix")
    st.dataframe(_counter_rows(_count_by(insights, "insight_type"), label="insight_type"))
    if scores:
        st.write("Top opportunities")
        st.dataframe(_score_rows(scores[:10]))
    if topics:
        st.write("Top topic keywords")
        _render_keyword_cloud(st, _topic_keyword_weights(topics))
    if reports:
        st.write("Latest report")
        st.markdown(reports[0].markdown[:3000])
    if jobs:
        st.write("Recent jobs")
        st.dataframe(_job_rows(jobs[:10]))


def _render_connections(st: Any, connections: list[SourceConnection]) -> None:
    st.subheader("Source Connections")
    st.info(
        "The dashboard does not accept social-network passwords or browser sessions. "
        "Configure approved API credentials locally, then pull data through reviewed collectors or manual imports."
    )
    st.dataframe(connection_rows(connections))
    for connection in connections:
        with st.expander(f"{connection.priority}. {connection.name} / {connection.status}"):
            st.write({"access": connection.access, "package": connection.package, "policy": connection.policy})
            st.write(
                {
                    "required_keys": connection.required_keys,
                    "optional_keys": connection.optional_keys,
                    "setup_doc": connection.setup_doc,
                }
            )
            writable_keys = [
                key
                for key in _ordered_unique(
                    connection.feature_keys + connection.required_keys + connection.optional_keys
                )
                if key in source_writable_keys(connection.source_id)
            ]
            if not writable_keys:
                st.caption("This source has no local settings to save.")
                continue
            form = st.form(f"connect-{connection.source_id}") if hasattr(st, "form") else nullcontext()
            submit_owner = form if hasattr(form, "form_submit_button") else st
            with form:
                values: dict[str, Any] = {}
                for key in writable_keys:
                    if key in connection.feature_keys:
                        values[key] = "true" if st.checkbox(key, value=connection.enabled) else "false"
                    else:
                        values[key] = st.text_input(key, value="", type="password")
                submitted = (
                    submit_owner.form_submit_button("Save Local Settings")
                    if hasattr(submit_owner, "form_submit_button")
                    else st.button(f"Save {connection.name}")
                )
            if submitted:
                try:
                    saved = save_source_settings(connection.source_id, values)
                    st.success(f"Saved local settings: {', '.join(saved.written_keys) or 'none'}")
                    if saved.warnings:
                        st.warning(" ".join(saved.warnings))
                except ValueError as exc:
                    st.error(str(exc))


def _render_provider_adapters(st: Any, provider_rows: list[dict[str, Any]]) -> None:
    st.subheader("Paid Provider Adapters")
    st.caption(
        "Brandwatch, Talkwalker, Meltwater, Sprinklr, and Brand24 adapters use local settings only. "
        "Sprinklr and Brand24 stay blocked until a real tenant endpoint path is configured."
    )
    st.dataframe(provider_rows)
    for row in provider_rows:
        with st.expander(f"{row['provider']} / {row['status']}"):
            st.write(
                {
                    "required_keys": row["required_keys"],
                    "missing_keys": row["missing_keys"],
                    "endpoint_template": row["endpoint_template"],
                    "unresolved_placeholders": row["unresolved_placeholders"],
                    "docs": row["docs"],
                    "notes": row["notes"],
                }
            )
            writable_keys = list(row.get("writable_keys") or [])
            if not writable_keys:
                st.caption("This provider has no local settings to save.")
                continue
            form = st.form(f"provider-{row['provider_id']}") if hasattr(st, "form") else nullcontext()
            submit_owner = form if hasattr(form, "form_submit_button") else st
            with form:
                values: dict[str, Any] = {}
                credential_keys = set(row.get("credential_keys") or [])
                for key in writable_keys:
                    if key == row["feature_key"]:
                        values[key] = "true" if st.checkbox(key, value=row["enabled"]) else "false"
                    else:
                        input_type = "password" if key in credential_keys else "default"
                        values[key] = st.text_input(key, value="", type=input_type)
                submitted = (
                    submit_owner.form_submit_button("Save Provider Settings")
                    if hasattr(submit_owner, "form_submit_button")
                    else st.button(f"Save {row['provider']}")
                )
            if submitted:
                try:
                    saved = save_provider_settings(row["provider_id"], values)
                    st.success(f"Saved provider settings: {', '.join(saved.written_keys) or 'none'}")
                    if saved.warnings:
                        st.warning(" ".join(saved.warnings))
                except ValueError as exc:
                    st.error(str(exc))


def _render_viral_radar(
    st: Any,
    repo: Any,
    project: Project,
    candidates: list[TrendCandidate],
    observations: list[TrendObservation],
    origins: list[OriginCandidate],
    scores: list[Score],
    jobs: list[Job],
    watchlists: list[Watchlist],
    snapshots: list[SourceSnapshot],
    schedules: list[ViralSchedule],
) -> None:
    st.subheader("Viral Radar")
    st.write("Watchlists")
    st.dataframe(_watchlist_rows(watchlists))
    st.write("Recent source snapshots")
    st.dataframe(_snapshot_rows(snapshots))
    st.write("Local schedules")
    st.dataframe(_schedule_rows(schedules))
    with st.expander("Add Watchlist"):
        name = st.text_input("Watchlist name", value="Tracked hashtags")
        watchlist_type = st.text_input("Watchlist type", value="hashtag")
        values_text = st.text_input("Values, comma separated", value="")
        if st.button("Save Watchlist"):
            values = [value.strip() for value in values_text.split(",") if value.strip()]
            watchlist = repo.upsert_watchlist(
                project_id=project.id,
                name=name,
                watchlist_type=watchlist_type,
                values=values,
            )
            st.success(f"Saved watchlist: {watchlist.name}")
    with st.expander("Schedule Viral Pipeline"):
        schedule_name = st.text_input("Schedule name", value="daily-viral-radar")
        interval = st.number_input("Interval seconds", min_value=60, max_value=2_592_000, value=86400)
        bucket = st.text_input("Bucket", value="day")
        if st.button("Save Schedule"):
            schedule = create_viral_schedule(
                repo,
                project.id,
                name=schedule_name,
                interval_seconds=int(interval),
                bucket=bucket,
                graph_type="none",
            )
            st.success(f"Saved schedule: {schedule.name}")
    if st.button("Run Due Schedules"):
        st.json(run_due_viral_schedules(repo))
    viral_jobs = [job for job in jobs if job.job_type == "viral_pipeline"]
    if viral_jobs:
        st.write("Latest viral job")
        st.dataframe(_job_rows(viral_jobs[:5]))
    if not candidates:
        st.info("No viral trends yet. Run `foxboo-signal viral run PROJECT_ID` after importing or pulling data.")
        return
    st.write("Trend candidates")
    st.dataframe(_viral_rows(candidates, observations, origins, scores))
    st.write("Origin trail")
    st.dataframe(_origin_rows(origins))
    st.write("Trend observations")
    st.dataframe(_observation_rows(observations))


def _render_pull_data(
    st: Any,
    repo: Any,
    project: Project,
    connections: list[SourceConnection],
    provider_rows: list[dict[str, Any]],
) -> None:
    st.subheader("Pull Data")
    st.caption("Pulls use approved source APIs or manual snapshots only. Credentials are read from local settings.")
    source = st.selectbox("Source", connections, format_func=lambda item: item.name)
    defaults = source.default_parameters
    query = st.text_input("Query or keyword", value="")
    max_results = st.number_input(
        "Max results",
        min_value=1,
        max_value=100,
        value=int(defaults.get("max_results") or 25),
    )
    since = st.text_input("Since", value="")
    until = st.text_input("Until", value="")
    cursor = st.text_input("Resume cursor", value="")
    if st.button("Pull Source Data"):
        params = _dashboard_source_params(source, query)
        result = pull_social_source(
            repo,
            SocialPullRequest(
                project_id=project.id,
                source=source.source_id,
                query=query or None,
                max_results=int(max_results),
                since=since or None,
                until=until or None,
                cursor=cursor or None,
                source_params=params,
            ),
        )
        if result["ok"]:
            st.success(f"Pull finished. job_id: {result['job_id']}")
        else:
            st.warning("Pull did not run. Check source settings and setup notes.")
        st.json(result)
    if st.button("Analyze Now"):
        st.json(run_analysis(repo, project.id))
    st.write("Paid provider pull")
    provider = st.selectbox("Provider adapter", provider_rows, format_func=lambda item: item["provider"])
    provider_query = st.text_input("Provider query", value=query)
    provider_max_results = st.number_input(
        "Provider max results",
        min_value=1,
        max_value=100,
        value=25,
    )
    provider_since = st.text_input("Provider since", value=since)
    provider_until = st.text_input("Provider until", value=until)
    provider_cursor = st.text_input("Provider resume cursor", value="")
    if st.button("Pull Provider Data"):
        result = collect_provider_signals(
            repo,
            ProviderPullRequest(
                project_id=project.id,
                provider=provider["provider_id"],
                query=provider_query,
                max_results=int(provider_max_results),
                since=provider_since or None,
                until=provider_until or None,
                cursor=provider_cursor or None,
            ),
        )
        if result["ok"]:
            st.success(f"Provider pull finished. job_id: {result['job_id']}")
        else:
            st.warning("Provider pull did not run. Check adapter settings and vendor contract notes.")
        st.json(result)


def _render_sources(st: Any, sources: list[Source], items: list[ContentItem]) -> None:
    st.subheader("Sources And Links")
    st.dataframe(_source_rows(sources))
    linked_items = [item for item in items if item.url or item.canonical_url]
    st.write("Evidence links")
    st.dataframe(_content_rows(linked_items, include_text=False))


def _render_content(st: Any, items: list[ContentItem]) -> None:
    st.subheader("Content Items")
    st.dataframe(_content_rows(items, include_text=True))


def _render_insights(st: Any, insights: list[Insight], items: list[ContentItem]) -> None:
    st.subheader("Insights")
    item_lookup = {item.id: item for item in items}
    st.dataframe(_insight_rows(insights))
    for insight in insights:
        title = f"{insight.insight_type}: {insight.summary or insight.text[:90]}"
        with st.expander(title):
            st.write(insight.text)
            st.write({"claim_risk": insight.claim_risk, "proof_needed": insight.proof_needed})
            evidence_rows = [
                _content_row(item_lookup[item_id], include_text=True)
                for item_id in insight.evidence_item_ids
                if item_id in item_lookup
            ]
            st.write("Evidence")
            st.dataframe(evidence_rows)


def _render_topics(st: Any, topics: list[Topic], items: list[ContentItem]) -> None:
    st.subheader("Topics")
    _render_keyword_cloud(st, _topic_keyword_weights(topics))
    item_lookup = {item.id: item for item in items}
    for topic in topics:
        with st.expander(f"{topic.label} ({len(topic.item_ids)} items)"):
            st.write(topic.summary or "No summary yet.")
            st.write({"keywords": topic.keywords, "source_distribution": topic.source_distribution})
            st.dataframe(
                [
                    _content_row(item_lookup[item_id], include_text=True)
                    for item_id in topic.item_ids
                    if item_id in item_lookup
                ]
            )


def _render_scores(st: Any, scores: list[Score]) -> None:
    st.subheader("Scores")
    st.dataframe(_score_rows(scores))


def _render_reports(st: Any, reports: list[Report]) -> None:
    st.subheader("Reports")
    for report in reports:
        with st.expander(f"{report.title} / {report.report_type}"):
            st.download_button("Download Markdown", report.markdown, file_name=f"{report.id}.md")
            st.markdown(report.markdown)


def _render_graph(st: Any, nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> None:
    st.subheader("Graph")
    st.write("Nodes")
    st.dataframe(nodes)
    st.write("Edges")
    st.dataframe(edges)


def _dashboard_source_params(source: SourceConnection, query: str) -> dict[str, Any]:
    if source.source_id == "google_trends" and query:
        return {"keywords": [query]}
    return {}


def _ordered_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            result.append(value)
            seen.add(value)
    return result


def _count_by(values: list[Any], attr: str) -> Counter[str]:
    counter: Counter[str] = Counter()
    for value in values:
        item = getattr(value, attr, None) or "unknown"
        counter[str(item)] += 1
    return counter


def _counter_rows(counter: Counter[str], *, label: str) -> list[dict[str, Any]]:
    return [{label: key, "count": value} for key, value in counter.most_common()]


def _source_rows(sources: list[Source]) -> list[dict[str, Any]]:
    return [
        {
            "name": source.name,
            "type": source.type,
            "base_url": source.base_url,
            "enabled": source.enabled,
            "compliance_notes": source.compliance_notes,
            "created_at": source.created_at,
        }
        for source in sources
    ]


def _content_rows(items: list[ContentItem], *, include_text: bool) -> list[dict[str, Any]]:
    return [_content_row(item, include_text=include_text) for item in items]


def _content_row(item: ContentItem, *, include_text: bool) -> dict[str, Any]:
    row = {
        "id": item.id,
        "title": item.title,
        "platform": item.platform,
        "content_type": item.content_type,
        "language": item.language,
        "url": item.canonical_url or item.url,
        "collected_at": item.collected_at,
    }
    if include_text:
        row["text_preview"] = item.body_text[:240]
    return row


def _insight_rows(insights: list[Insight]) -> list[dict[str, Any]]:
    return [
        {
            "type": insight.insight_type,
            "summary": insight.summary or insight.text[:160],
            "sentiment": insight.sentiment,
            "confidence": round(insight.confidence, 3),
            "score": round(insight.score, 3),
            "claim_risk": insight.claim_risk,
            "evidence_count": len(insight.evidence_item_ids),
            "proof_needed": insight.proof_needed,
        }
        for insight in insights
    ]


def _score_rows(scores: list[Score]) -> list[dict[str, Any]]:
    return [
        {
            "target_type": score.target_type,
            "score_name": score.score_name,
            "score_value": round(score.score_value, 3),
            "explanation": score.explanation,
            "components": score.components,
        }
        for score in scores
    ]


def _job_rows(jobs: list[Job]) -> list[dict[str, Any]]:
    return [
        {
            "job_type": job.job_type,
            "status": job.status,
            "progress": f"{job.progress_current}/{job.progress_total}",
            "eta_seconds": job.eta_seconds,
            "message": job.message,
            "created_at": job.created_at,
            "finished_at": job.finished_at,
        }
        for job in jobs
    ]


def _viral_rows(
    candidates: list[TrendCandidate],
    observations: list[TrendObservation],
    origins: list[OriginCandidate],
    scores: list[Score],
) -> list[dict[str, Any]]:
    latest: dict[str, TrendObservation] = {}
    for observation in observations:
        current = latest.get(observation.candidate_id)
        if current is None or observation.window_start > current.window_start:
            latest[observation.candidate_id] = observation
    origin_lookup = {origin.candidate_id: origin for origin in origins if origin.origin_rank == 1}
    score_lookup: dict[tuple[str, str], float] = {}
    for score in scores:
        if score.target_type == "trend_candidate":
            score_lookup[(score.target_id, score.score_name)] = score.score_value
    rows = []
    for candidate in candidates:
        observation = latest.get(candidate.id)
        origin = origin_lookup.get(candidate.id)
        rows.append(
            {
                "label": candidate.label,
                "type": candidate.candidate_type,
                "viral": round(score_lookup.get((candidate.id, "viral"), 0), 3),
                "pre_viral": round(score_lookup.get((candidate.id, "pre_viral"), 0), 3),
                "mentions": observation.mention_count if observation else 0,
                "engagement": round(observation.total_engagement, 3) if observation else 0,
                "source_spread": round(observation.source_spread, 3) if observation else 0,
                "origin_type": origin.origin_type if origin else "unknown",
                "origin_confidence": round(origin.confidence, 3) if origin else 0,
                "evidence_count": len(candidate.evidence_item_ids),
                "first_seen": candidate.first_seen,
                "last_seen": candidate.last_seen,
            }
        )
    return sorted(rows, key=lambda row: (row["pre_viral"], row["viral"], row["mentions"]), reverse=True)


def _origin_rows(origins: list[OriginCandidate]) -> list[dict[str, Any]]:
    return [
        {
            "candidate_id": origin.candidate_id,
            "content_item_id": origin.content_item_id,
            "origin_type": origin.origin_type,
            "rank": origin.origin_rank,
            "confidence": round(origin.confidence, 3),
            "published_at": origin.published_at,
            "first_seen_at": origin.first_seen_at,
            "reason": origin.reason,
        }
        for origin in origins
    ]


def _observation_rows(observations: list[TrendObservation]) -> list[dict[str, Any]]:
    return [
        {
            "candidate_id": observation.candidate_id,
            "window_start": observation.window_start,
            "bucket": observation.bucket,
            "mentions": observation.mention_count,
            "creators": observation.unique_creators,
            "engagement": round(observation.total_engagement, 3),
            "growth": round(observation.growth_score, 3),
            "acceleration": round(observation.acceleration, 3),
            "source_spread": round(observation.source_spread, 3),
            "confidence": round(observation.confidence, 3),
        }
        for observation in observations
    ]


def _watchlist_rows(watchlists: list[Watchlist]) -> list[dict[str, Any]]:
    return [
        {
            "name": watchlist.name,
            "type": watchlist.watchlist_type,
            "values": ", ".join(watchlist.values),
            "active": watchlist.active,
            "updated_at": watchlist.updated_at,
        }
        for watchlist in watchlists
    ]


def _snapshot_rows(snapshots: list[SourceSnapshot]) -> list[dict[str, Any]]:
    return [
        {
            "source": snapshot.source_name,
            "platform": snapshot.platform,
            "type": snapshot.snapshot_type,
            "items": snapshot.item_count,
            "has_cursor": bool(snapshot.cursor),
            "cursor_fingerprint": _fingerprint(snapshot.cursor),
            "created_at": snapshot.created_at,
        }
        for snapshot in snapshots
    ]


def _fingerprint(value: str | None) -> str | None:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def _schedule_rows(schedules: list[ViralSchedule]) -> list[dict[str, Any]]:
    return [
        {
            "name": schedule.name,
            "bucket": schedule.bucket,
            "interval_seconds": schedule.interval_seconds,
            "active": schedule.active,
            "next_run_at": schedule.next_run_at,
            "last_run_at": schedule.last_run_at,
            "iterations_run": schedule.iterations_run,
        }
        for schedule in schedules
    ]


def _topic_keyword_weights(topics: list[Topic]) -> Counter[str]:
    counter: Counter[str] = Counter()
    for topic in topics:
        for keyword in topic.keywords:
            counter[keyword] += max(1, len(topic.item_ids))
    return counter


def _render_keyword_cloud(st: Any, weights: Counter[str]) -> None:
    if not weights:
        st.info("No topic keywords yet. Run analysis first.")
        return
    maximum = max(weights.values())
    chips = []
    for keyword, weight in weights.most_common(40):
        size = 0.85 + (weight / maximum) * 0.85
        chips.append(
            "<span style='display:inline-block;margin:4px;padding:4px 8px;"
            "border:1px solid #d0d7de;border-radius:6px;"
            f"font-size:{size:.2f}rem'>{escape(keyword)}</span>"
        )
    st.markdown("".join(chips), unsafe_allow_html=True)


if __name__ == "__main__":
    main()
