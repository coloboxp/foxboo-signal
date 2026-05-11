"""Propagation graph builder for viral intelligence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import networkx as nx

from foxboo_signal.storage.models import ContentItem
from foxboo_signal.storage.repositories import FoxBooRepository


def build_propagation_graph(
    repo: FoxBooRepository,
    project_id: str,
    *,
    export_path: str | Path | None = None,
) -> dict[str, Any]:
    """Build a directed graph around trends, posts, creators, tags, sounds, and relations."""
    repo.clear_graph_edges_by_prefix(project_id, "viral_")
    items = {item.id: item for item in repo.list_content_items(project_id)}
    entities_by_item = _entities_by_item(repo, project_id)
    graph = nx.DiGraph()

    for candidate in repo.list_trend_candidates(project_id):
        candidate_node = repo.insert_graph_node(
            project_id=project_id,
            node_type="viral_trend",
            label=f"{candidate.candidate_type}:{candidate.label}",
            metadata={"candidate_id": candidate.id},
        )
        graph.add_node(candidate_node, label=candidate.label, node_type="viral_trend")
        for item_id in candidate.evidence_item_ids:
            item = items.get(item_id)
            if not item:
                continue
            item_node = _item_node(repo, project_id, item)
            graph.add_node(item_node, label=item.title or item.body_text[:60], node_type="content_item")
            repo.insert_graph_edge(
                project_id=project_id,
                source_node_id=candidate_node,
                target_node_id=item_node,
                edge_type="viral_candidate_contains_item",
                metadata={"candidate_id": candidate.id, "content_item_id": item.id},
            )
            graph.add_edge(candidate_node, item_node, edge_type="viral_candidate_contains_item", weight=1)
            for entity in entities_by_item.get(item.id, []):
                if entity.entity_type not in {"creator", "hashtag", "tag", "sound", "location", "domain"}:
                    continue
                entity_node = repo.insert_graph_node(
                    project_id=project_id,
                    node_type=f"viral_{entity.entity_type}",
                    label=entity.value,
                    metadata={"entity_id": entity.id, "content_item_id": item.id},
                )
                repo.insert_graph_edge(
                    project_id=project_id,
                    source_node_id=entity_node,
                    target_node_id=item_node,
                    edge_type="viral_entity_mentions_item",
                )
                graph.add_node(entity_node, label=entity.value, node_type=f"viral_{entity.entity_type}")
                graph.add_edge(entity_node, item_node, edge_type="viral_entity_mentions_item", weight=1)

    for relation in repo.list_item_relations(project_id):
        source_id = relation.get("source_content_item_id")
        target_id = relation.get("target_content_item_id")
        if not source_id or not target_id or source_id not in items or target_id not in items:
            continue
        source_node = _item_node(repo, project_id, items[source_id])
        target_node = _item_node(repo, project_id, items[target_id])
        repo.insert_graph_edge(
            project_id=project_id,
            source_node_id=target_node,
            target_node_id=source_node,
            edge_type=f"viral_propagates_to_{relation['relation_type']}",
            weight=float(relation.get("confidence") or 0.5),
            metadata={"relation_id": relation["id"]},
        )
        graph.add_edge(target_node, source_node, edge_type=relation["relation_type"], weight=1)

    degree = nx.degree_centrality(graph) if graph.number_of_nodes() else {}
    betweenness = nx.betweenness_centrality(graph) if graph.number_of_nodes() else {}
    top_nodes = sorted(
        (
            {
                "id": node_id,
                "label": graph.nodes[node_id].get("label"),
                "node_type": graph.nodes[node_id].get("node_type"),
                "degree": round(degree.get(node_id, 0), 4),
                "betweenness": round(betweenness.get(node_id, 0), 4),
            }
            for node_id in graph.nodes
        ),
        key=lambda row: (row["degree"], row["betweenness"]),
        reverse=True,
    )[:15]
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
        "weak_components": nx.number_weakly_connected_components(graph) if graph.number_of_nodes() else 0,
        "export_path": written,
    }


def _entities_by_item(repo: FoxBooRepository, project_id: str) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = {}
    for entity in repo.list_content_item_entities(project_id):
        result.setdefault(entity.content_item_id, []).append(entity)
    return result


def _item_node(repo: FoxBooRepository, project_id: str, item: ContentItem) -> str:
    label = item.title or item.url or item.body_text[:60]
    return repo.insert_graph_node(
        project_id=project_id,
        node_type="viral_content_item",
        label=label,
        metadata={"content_item_id": item.id},
    )
