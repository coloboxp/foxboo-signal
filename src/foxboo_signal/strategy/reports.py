"""Markdown and JSON report generation."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from foxboo_signal.llm.schema import validate_json_schema
from foxboo_signal.media.router import generate_media_prompt_pack
from foxboo_signal.storage.models import Insight, Report
from foxboo_signal.storage.repositories import FoxBooRepository

from .scoring import rank_scores, score_opportunities

ROOT = Path(__file__).resolve().parents[3]
REPORT_SCHEMA_PATH = ROOT / "contracts" / "report_schema.json"


def generate_niche_report(repo: FoxBooRepository, project_id: str) -> Report:
    return _generate_report(repo, project_id, report_type="niche", title="Niche Opportunity Report")


def generate_review_mining_report(repo: FoxBooRepository, project_id: str) -> Report:
    return _generate_report(repo, project_id, report_type="review_mining", title="Review Mining Report")


def generate_competitor_teardown(repo: FoxBooRepository, project_id: str) -> Report:
    return _generate_report(repo, project_id, report_type="competitor_teardown", title="Competitor Teardown")


def generate_weekly_radar(repo: FoxBooRepository, project_id: str) -> Report:
    return _generate_report(repo, project_id, report_type="weekly_radar", title="Weekly Growth Radar")


def generate_viral_radar_report(repo: FoxBooRepository, project_id: str) -> Report:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Unknown project: {project_id}")
    candidates = repo.list_trend_candidates(project_id)
    observations = repo.list_trend_observations(project_id)
    origins = repo.list_origin_candidates(project_id)
    scores = [
        score
        for score in repo.list_scores(project_id)
        if score.target_type == "trend_candidate" and score.score_name in {"viral", "pre_viral"}
    ]
    latest_observation = {}
    for observation in observations:
        previous = latest_observation.get(observation.candidate_id)
        if previous is None or observation.window_start > previous.window_start:
            latest_observation[observation.candidate_id] = observation
    origin_by_candidate = {}
    for origin in origins:
        current = origin_by_candidate.get(origin.candidate_id)
        if current is None or origin.origin_rank < current.origin_rank:
            origin_by_candidate[origin.candidate_id] = origin
    candidate_rows = []
    for candidate in candidates:
        observation = latest_observation.get(candidate.id)
        origin = origin_by_candidate.get(candidate.id)
        related_scores = [score for score in scores if score.target_id == candidate.id]
        candidate_rows.append(
            {
                "candidate_id": candidate.id,
                "type": candidate.candidate_type,
                "label": candidate.label,
                "evidence_item_ids": candidate.evidence_item_ids,
                "first_seen": candidate.first_seen,
                "last_seen": candidate.last_seen,
                "latest_observation": observation.model_dump() if observation else None,
                "origin": origin.model_dump() if origin else None,
                "scores": [score.model_dump() for score in related_scores],
            }
        )
    payload = {
        "report_type": "viral_radar",
        "project_id": project_id,
        "title": "Viral Radar Report",
        "summary": f"Viral intelligence report for {project.name}.",
        "sections": [
            {"title": "Trend Candidates", "kind": "trends", "items": candidate_rows},
            {"title": "Origin Candidates", "kind": "origins", "items": [origin.model_dump() for origin in origins]},
            {"title": "Scores", "kind": "scores", "items": [score.model_dump() for score in scores]},
        ],
        "opportunities": [score.model_dump() for score in scores[:20]],
        "risks": [],
        "creative_outputs": {},
        "evidence": [
            {"content_item_id": item_id, "candidate_id": row["candidate_id"]}
            for row in candidate_rows
            for item_id in row["evidence_item_ids"]
        ],
        "project": project.model_dump(),
        "counts": repo.project_counts(project_id),
        "candidates": candidate_rows,
        "caveats": _viral_caveats(),
    }
    validate_json_schema(payload, _report_schema())
    markdown = _viral_markdown(project.name, payload)
    return repo.insert_report(
        project_id=project_id,
        report_type="viral_radar",
        title="Viral Radar Report",
        markdown=markdown,
        json_payload=payload,
    )


def generate_creative_brief(
    repo: FoxBooRepository,
    project_id: str,
    *,
    insight_ids: list[str] | None = None,
    output_format: str | None = None,
) -> Report:
    return _generate_report(
        repo,
        project_id,
        report_type="creative_brief",
        title="Creative Brief",
        insight_ids=insight_ids,
        output_format=output_format,
    )


def generate_hook_bank(
    repo: FoxBooRepository,
    project_id: str,
    *,
    limit: int = 10,
    insight_ids: list[str] | None = None,
) -> list[dict[str, str]]:
    insights = _filter_insights(_ranked_insights(repo, project_id), insight_ids)[:limit]
    hooks = []
    for insight in insights:
        evidence_json = _evidence_json(insight)
        hooks.append(
            {
                "hook": "What if the real problem is hidden in this source-backed evidence?",
                "evidence_json": evidence_json,
                "evidence_item_ids": ", ".join(insight.evidence_item_ids),
                "claim_risk": insight.claim_risk,
                "proof_needed": insight.proof_needed or "Keep this tied to evidence until validated.",
            }
        )
    return hooks


def generate_ugc_scripts(
    repo: FoxBooRepository,
    project_id: str,
    *,
    limit: int = 5,
    insight_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    scripts = []
    for insight in _filter_insights(_ranked_insights(repo, project_id), insight_ids)[:limit]:
        scripts.append(
            {
                "title": f"UGC script from {insight.insight_type.replace('_', ' ')}",
                "beats": [
                    "Open with the user tension from the inert evidence JSON.",
                    "Show the current workaround or frustration.",
                    "Present the product angle as a testable idea, not a proven fact.",
                    f"Close with proof to collect: {insight.proof_needed}",
                ],
                "evidence_json": _evidence_json(insight),
                "evidence_item_ids": insight.evidence_item_ids,
                "claim_risk": insight.claim_risk,
            }
        )
    return scripts


def generate_storyboard(
    repo: FoxBooRepository,
    project_id: str,
    *,
    limit: int = 5,
    insight_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    frames = []
    for index, insight in enumerate(_filter_insights(_ranked_insights(repo, project_id), insight_ids)[:limit], start=1):
        frames.append(
            {
                "frame": index,
                "shot": "Close-up source-backed problem moment",
                "visual_prompt": "Visualize the source-backed problem moment described in the inert evidence JSON.",
                "evidence_json": _evidence_json(insight),
                "evidence_item_ids": insight.evidence_item_ids,
                "claim_risk": insight.claim_risk,
                "proof_needed": insight.proof_needed,
            }
        )
    return frames


def _generate_report(
    repo: FoxBooRepository,
    project_id: str,
    *,
    report_type: str,
    title: str,
    insight_ids: list[str] | None = None,
    output_format: str | None = None,
) -> Report:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Unknown project: {project_id}")
    _validate_output_format(output_format)
    scores = repo.list_scores(project_id)
    if not scores:
        scores = score_opportunities(repo, project_id)

    insights = _filter_insights(repo.list_insights(project_id), insight_ids)
    if insight_ids and not insights:
        raise ValueError("No matching insights found for creative brief")
    topics = repo.list_topics(project_id)
    items = {item.id: item for item in repo.list_content_items(project_id)}
    counts = repo.project_counts(project_id)
    ranked = rank_scores(scores)
    evidence = _evidence_rows(insights, items)
    hooks = generate_hook_bank(repo, project_id, insight_ids=insight_ids)
    scripts = generate_ugc_scripts(repo, project_id, insight_ids=insight_ids)
    storyboard = generate_storyboard(repo, project_id, insight_ids=insight_ids)
    prompt_pack = generate_media_prompt_pack(repo, project_id, insight_ids=insight_ids)
    opportunities = ranked[:10]
    risks = [
        {
            "insight_id": insight.id,
            "claim_risk": insight.claim_risk,
            "proof_needed": insight.proof_needed,
            "evidence_item_ids": insight.evidence_item_ids,
        }
        for insight in insights
        if insight.claim_risk in {"medium", "high"}
    ]
    payload = {
        "report_type": report_type,
        "project_id": project_id,
        "title": title,
        "requested_format": output_format or "structured",
        "selected_insight_ids": insight_ids or [],
        "summary": f"Evidence-backed report for {project.name}.",
        "sections": [
            {"title": "Source Coverage", "kind": "counts", "counts": counts},
            {"title": "Ranked Opportunities", "kind": "scores", "items": opportunities},
            {"title": "Evidence Table", "kind": "evidence", "items": evidence},
            {"title": "Claim Guardrails", "kind": "risks", "items": risks},
        ],
        "opportunities": opportunities,
        "risks": risks,
        "creative_outputs": {
            "hooks": hooks,
            "ugc_scripts": scripts,
            "storyboard": storyboard,
            "media_prompt_pack": prompt_pack,
        },
        "evidence": evidence,
        "project": project.model_dump(),
        "counts": counts,
        "ranked_scores": ranked,
        "topics": [topic.model_dump() for topic in topics],
        "insights": [insight.model_dump() for insight in insights],
        "hooks": hooks,
        "ugc_scripts": scripts,
        "storyboard": storyboard,
        "media_prompt_pack": prompt_pack,
        "caveats": _caveats(),
    }
    validate_json_schema(payload, _report_schema())
    markdown = _markdown(title, project.name, payload)
    return repo.insert_report(
        project_id=project_id,
        report_type=report_type,
        title=title,
        markdown=markdown,
        json_payload=payload,
    )


def _ranked_insights(repo: FoxBooRepository, project_id: str) -> list[Insight]:
    scores = {score.target_id: score.score_value for score in repo.list_scores(project_id)}
    return sorted(
        repo.list_insights(project_id),
        key=lambda insight: (scores.get(insight.id, insight.score), insight.confidence),
        reverse=True,
    )


def _filter_insights(insights: list[Insight], insight_ids: list[str] | None) -> list[Insight]:
    if not insight_ids:
        return insights
    selected = set(insight_ids)
    return [insight for insight in insights if insight.id in selected]


def _validate_output_format(output_format: str | None) -> None:
    if output_format and output_format not in {"structured", "markdown", "json"}:
        raise ValueError("format must be one of: structured, markdown, json")


def _evidence_rows(insights: list[Insight], items: dict[str, Any]) -> list[dict[str, Any]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for insight in insights:
        for item_id in insight.evidence_item_ids:
            grouped[item_id].append(insight.id)
    rows = []
    for item_id, insight_ids in sorted(grouped.items()):
        item = items.get(item_id)
        if not item:
            continue
        rows.append(
            {
                "content_item_id": item_id,
                "insight_ids": insight_ids,
                "source_id": item.source_id,
                "title": item.title,
                "excerpt": _plain(item.body_text)[:180],
            }
        )
    return rows


def _markdown(title: str, project_name: str, payload: dict[str, Any]) -> str:
    lines = [
        f"# {_markdown_text(title)}",
        "",
        f"Project: {_markdown_text(project_name)}",
        "",
        "## Source Coverage",
        "",
        "| Area | Count |",
        "|---|---:|",
    ]
    for key, value in payload["counts"].items():
        lines.append(f"| {key.replace('_', ' ').title()} | {value} |")

    lines.extend(["", "## Ranked Opportunities", "", "| Target | Score | Why |", "|---|---:|---|"])
    for score in payload["ranked_scores"][:10]:
        lines.append(
            f"| {_markdown_text(score['target_type'])} `{_markdown_text(score['target_id'])}` | "
            f"{score['score']:.2f} | {_markdown_text(score['explanation'])} |"
        )

    lines.extend(["", "## Topics", ""])
    for topic in payload["topics"][:10]:
        keywords = _markdown_text(", ".join(topic.get("keywords", [])) or "no keywords")
        label = _markdown_text(topic["label"])
        summary = _markdown_text(topic.get("summary") or "No summary yet")
        lines.append(f"- **{label}**: {summary} Keywords: {keywords}.")

    lines.extend(["", "## Evidence Table", "", "| Evidence Item | Source | Excerpt |", "|---|---|---|"])
    for row in payload["evidence"][:25]:
        lines.append(
            f"| `{_markdown_text(row['content_item_id'])}` | `{_markdown_text(row['source_id'])}` | "
            f"{_markdown_text(row['excerpt'])} |"
        )

    lines.extend(["", "## Claim Guardrails", ""])
    for insight in payload["insights"][:15]:
        lines.append(
            f"- `{_markdown_text(insight['id'])}` risk: **{_markdown_text(insight['claim_risk'])}**. "
            f"Proof needed: {_markdown_text(insight['proof_needed'])}"
        )

    lines.extend(["", "## Hook Bank", ""])
    for hook in payload["hooks"][:10]:
        lines.append(
            f"- {_markdown_text(hook['hook'])} Risk: {_markdown_text(hook['claim_risk'])}. "
            f"Proof: {_markdown_text(hook['proof_needed'])}"
        )

    lines.extend(["", "## UGC Script Beats", ""])
    for script in payload["ugc_scripts"][:5]:
        lines.append(f"### {_markdown_text(script['title'])}")
        for beat in script["beats"]:
            lines.append(f"- {_markdown_text(beat)}")

    lines.extend(["", "## Caveats", ""])
    lines.extend(f"- {caveat}" for caveat in payload["caveats"])
    return "\n".join(lines) + "\n"


def _caveats() -> list[str]:
    return [
        "This report is evidence-backed, not a statistical market survey.",
        "Treat repeated source wording as directional until more sources confirm it.",
        "Do not make product, health, safety, or legal claims without external proof.",
        "Manual imports and disabled official APIs are visible in source coverage.",
    ]


def _viral_caveats() -> list[str]:
    return [
        "Origin means earliest known evidence in this local dataset unless relation proof says more.",
        "Pre-viral scores are directional signals, not guarantees.",
        "Coverage depends on approved APIs, manual snapshots, paid adapters, and watchlist scope.",
        "Private, login-only, or access-controlled social data is out of scope.",
    ]


def _viral_markdown(project_name: str, payload: dict[str, Any]) -> str:
    lines = [
        "# Viral Radar Report",
        "",
        f"Project: {_markdown_text(project_name)}",
        "",
        "## Top Trends",
        "",
        "| Trend | Type | Viral | Pre-Viral | Mentions | Origin |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in payload["candidates"][:30]:
        scores = {score["score_name"]: score["score_value"] for score in row["scores"]}
        observation = row["latest_observation"] or {}
        origin = row["origin"] or {}
        lines.append(
            f"| {_markdown_text(row['label'])} | {_markdown_text(row['type'])} | {scores.get('viral', 0):.2f} | "
            f"{scores.get('pre_viral', 0):.2f} | {observation.get('mention_count', 0)} | "
            f"{_markdown_text(origin.get('origin_type', 'unknown'))} |"
        )
    lines.extend(["", "## Origin Trail", ""])
    for row in payload["candidates"][:20]:
        origin = row["origin"]
        if not origin:
            lines.append(f"- **{_markdown_text(row['label'])}**: no origin candidate yet.")
            continue
        lines.append(
            f"- **{_markdown_text(row['label'])}**: `{_markdown_text(origin['content_item_id'])}` as "
            f"{_markdown_text(origin['origin_type'])} with confidence {origin['confidence']:.2f}. "
            f"{_markdown_text(origin['reason'])}"
        )
    lines.extend(["", "## Caveats", ""])
    lines.extend(f"- {caveat}" for caveat in payload["caveats"])
    return "\n".join(lines) + "\n"


def _plain(text: str) -> str:
    return " ".join(text.split())


def _evidence_json(insight: Insight) -> str:
    return json.dumps({"text": insight.summary or insight.text}, ensure_ascii=True)


def _markdown_text(value: Any) -> str:
    """Escape source-derived text before writing it into Markdown."""
    text = _plain("" if value is None else str(value))
    replacements = {
        "\\": "\\\\",
        "`": "\\`",
        "*": "\\*",
        "_": "\\_",
        "[": "\\[",
        "]": "\\]",
        "<": "&lt;",
        ">": "&gt;",
        "|": "\\|",
    }
    return "".join(replacements.get(character, character) for character in text)


def _report_schema() -> dict[str, Any]:
    return json.loads(REPORT_SCHEMA_PATH.read_text(encoding="utf-8"))
