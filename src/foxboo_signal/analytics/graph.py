"""Graph builder for sources, topics, content, and insights."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import networkx as nx

from foxboo_signal.storage.models import ContentItem, Insight, Topic
from foxboo_signal.storage.repositories import FoxBooRepository

HASHTAG_RE = re.compile(r"(?<!\w)#([A-Za-z][A-Za-z0-9_]{1,40})")
MENTION_RE = re.compile(r"(?<!\w)@([A-Za-z][A-Za-z0-9_]{1,40})")


def build_social_graph(
    repo: FoxBooRepository,
    project_id: str,
    *,
    export_path: str | Path | None = None,
) -> dict[str, Any]:
    """Build and persist a lightweight social research graph."""
    items = repo.list_content_items(project_id)
    insights = repo.list_insights(project_id)
    topics = repo.list_topics(project_id)
    _persist_graph(repo, project_id, items, insights, topics)

    graph = _networkx_graph(repo, project_id)
    degree = nx.degree_centrality(graph) if graph.number_of_nodes() else {}
    betweenness = nx.betweenness_centrality(graph, weight="weight") if graph.number_of_nodes() else {}
    communities = _communities(graph)
    top_nodes = _rank_nodes(graph, degree, betweenness)
    bridge_nodes = sorted(
        (
            {
                "id": node_id,
                "label": graph.nodes[node_id].get("label"),
                "node_type": graph.nodes[node_id].get("node_type"),
                "betweenness": round(value, 4),
            }
            for node_id, value in betweenness.items()
            if value > 0
        ),
        key=lambda row: row["betweenness"],
        reverse=True,
    )[:10]

    written = None
    if export_path:
        path = Path(export_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        nx.write_gexf(graph, path)
        written = str(path)

    return {
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "top_nodes": top_nodes,
        "bridge_nodes": bridge_nodes,
        "communities": communities,
        "export_path": written,
    }


def _persist_graph(
    repo: FoxBooRepository,
    project_id: str,
    items: list[ContentItem],
    insights: list[Insight],
    topics: list[Topic],
) -> None:
    item_nodes: dict[str, str] = {}
    for item in items:
        label = item.title or item.url or item.body_text[:60]
        item_nodes[item.id] = repo.insert_graph_node(
            project_id=project_id,
            node_type="content_item",
            label=label,
            metadata={"content_item_id": item.id},
        )
        if item.source_id:
            source_node = repo.insert_graph_node(
                project_id=project_id,
                node_type="source",
                label=item.source_id,
                metadata={"source_id": item.source_id},
            )
            repo.insert_graph_edge(
                project_id=project_id,
                source_node_id=source_node,
                target_node_id=item_nodes[item.id],
                edge_type="source_contains_item",
            )
        for entity_type, entity in _entities(item.body_text):
            entity_node = repo.insert_graph_node(
                project_id=project_id,
                node_type=entity_type,
                label=entity,
                metadata={"content_item_id": item.id},
            )
            repo.insert_graph_edge(
                project_id=project_id,
                source_node_id=entity_node,
                target_node_id=item_nodes[item.id],
                edge_type="entity_mentioned_in_item",
            )

    for topic in topics:
        topic_node = repo.insert_graph_node(
            project_id=project_id,
            node_type="topic",
            label=topic.label,
            metadata={"topic_id": topic.id},
        )
        for item_id in topic.item_ids:
            item_node = item_nodes.get(item_id)
            if item_node:
                repo.insert_graph_edge(
                    project_id=project_id,
                    source_node_id=topic_node,
                    target_node_id=item_node,
                    edge_type="topic_contains_item",
                )

    for insight in insights:
        insight_node = repo.insert_graph_node(
            project_id=project_id,
            node_type=f"insight:{insight.insight_type}",
            label=insight.summary or insight.text[:80],
            metadata={"insight_id": insight.id},
        )
        for item_id in insight.evidence_item_ids:
            item_node = item_nodes.get(item_id)
            if item_node:
                repo.insert_graph_edge(
                    project_id=project_id,
                    source_node_id=insight_node,
                    target_node_id=item_node,
                    edge_type="insight_supported_by_item",
                    weight=max(insight.confidence, 0.1),
                )


def _entities(text: str) -> list[tuple[str, str]]:
    entities: list[tuple[str, str]] = []
    entities.extend(("hashtag", f"#{match.group(1).lower()}") for match in HASHTAG_RE.finditer(text))
    entities.extend(("mention", f"@{match.group(1).lower()}") for match in MENTION_RE.finditer(text))
    for marker in ("battery", "travel", "leak", "noise", "price", "small"):
        if marker in text.casefold():
            entities.append(("keyword", marker))
    return entities


def _networkx_graph(repo: FoxBooRepository, project_id: str) -> nx.Graph:
    graph = nx.Graph()
    for node in repo.list_graph_nodes(project_id):
        graph.add_node(
            node["id"],
            label=node["label"],
            node_type=node["node_type"],
            normalized_label=node["normalized_label"],
        )
    for edge in repo.list_graph_edges(project_id):
        source = edge["source_node_id"]
        target = edge["target_node_id"]
        weight = float(edge.get("weight") or 1)
        if graph.has_edge(source, target):
            graph[source][target]["weight"] += weight
        else:
            graph.add_edge(source, target, weight=weight, edge_type=edge["edge_type"])
    return graph


def _rank_nodes(
    graph: nx.Graph,
    degree: dict[str, float],
    betweenness: dict[str, float],
) -> list[dict[str, Any]]:
    rows = []
    for node_id in graph.nodes:
        rows.append(
            {
                "id": node_id,
                "label": graph.nodes[node_id].get("label"),
                "node_type": graph.nodes[node_id].get("node_type"),
                "degree": round(degree.get(node_id, 0), 4),
                "betweenness": round(betweenness.get(node_id, 0), 4),
            }
        )
    return sorted(rows, key=lambda row: (row["degree"], row["betweenness"]), reverse=True)[:10]


def _communities(graph: nx.Graph) -> list[list[str]]:
    if graph.number_of_nodes() == 0:
        return []
    return [
        sorted(graph.nodes[node].get("label", node) for node in component)
        for component in nx.connected_components(graph)
    ]
