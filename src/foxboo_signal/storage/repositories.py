"""Repository layer over the SQLite schema."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator
from uuid import uuid4

from .models import (
    ContentItem,
    ContentItemEntity,
    ContentItemFeature,
    Embedding,
    Insight,
    Job,
    OriginCandidate,
    SourceSnapshot,
    Project,
    RawItem,
    Report,
    Score,
    Source,
    Topic,
    TrendCandidate,
    TrendObservation,
    ViralSchedule,
    Watchlist,
)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _add_seconds_iso(timestamp: str, seconds: int) -> str:
    return (_parse_iso(timestamp) + timedelta(seconds=seconds)).isoformat()


def _parse_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class FoxBooRepository:
    """Small repository layer for project-scoped local data."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        self._transaction_depth = 0

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self._transaction_depth += 1
        try:
            yield
            if self._transaction_depth == 1:
                self.connection.commit()
        except Exception:
            if self._transaction_depth == 1:
                self.connection.rollback()
            raise
        finally:
            self._transaction_depth -= 1

    def _commit(self) -> None:
        if self._transaction_depth == 0:
            self.connection.commit()

    def create_project(
        self,
        name: str,
        *,
        category: str | None = None,
        country: str | None = None,
        target_audience: str | None = None,
        brand_rules: dict[str, Any] | None = None,
        claim_rules: dict[str, Any] | None = None,
        scoring_weights: dict[str, Any] | None = None,
    ) -> Project:
        timestamp = now_iso()
        project = Project(
            id=new_id("proj"),
            name=name,
            category=category,
            country=country,
            target_audience=target_audience,
            brand_rules=brand_rules or {},
            claim_rules=claim_rules or {},
            scoring_weights=scoring_weights or {},
            created_at=timestamp,
            updated_at=timestamp,
        )
        self.connection.execute(
            """
            INSERT INTO projects (
              id, name, category, country, target_audience, brand_rules_json,
              claim_rules_json, scoring_weights_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                project.id,
                project.name,
                project.category,
                project.country,
                project.target_audience,
                _dump(project.brand_rules),
                _dump(project.claim_rules),
                _dump(project.scoring_weights),
                project.created_at,
                project.updated_at,
            ),
        )
        self._commit()
        return project

    def get_project(self, project_id: str) -> Project | None:
        row = self.connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        return _project(row) if row else None

    def list_projects(self) -> list[Project]:
        rows = self.connection.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
        return [_project(row) for row in rows]

    def project_counts(self, project_id: str) -> dict[str, int]:
        """Return small project counters used by status views and reports."""
        tables = {
            "sources": "sources",
            "raw_items": "raw_items",
            "content_items": "content_items",
            "embeddings": "embeddings",
            "insights": "insights",
            "topics": "topics",
            "graph_nodes": "graph_nodes",
            "graph_edges": "graph_edges",
            "watchlists": "watchlists",
            "source_snapshots": "source_snapshots",
            "content_item_features": "content_item_features",
            "content_item_entities": "content_item_entities",
            "trend_candidates": "trend_candidates",
            "trend_observations": "trend_observations",
            "origin_candidates": "origin_candidates",
            "pipeline_checkpoints": "pipeline_checkpoints",
            "viral_schedules": "viral_schedules",
            "scores": "scores",
            "reports": "reports",
            "jobs": "jobs",
        }
        counts: dict[str, int] = {}
        for key, table in tables.items():
            row = self.connection.execute(
                f"SELECT COUNT(*) AS count FROM {table} WHERE project_id = ?",
                (project_id,),
            ).fetchone()
            counts[key] = int(row["count"])
        return counts

    def get_or_create_source(
        self,
        project_id: str,
        name: str,
        *,
        source_type: str = "manual",
        base_url: str | None = None,
        compliance_notes: str | None = None,
    ) -> Source:
        row = self.connection.execute(
            "SELECT * FROM sources WHERE project_id = ? AND name = ?",
            (project_id, name),
        ).fetchone()
        if row:
            return _source(row)
        source = Source(
            id=new_id("src"),
            project_id=project_id,
            name=name,
            type=source_type,
            base_url=base_url,
            compliance_notes=compliance_notes,
            created_at=now_iso(),
        )
        try:
            self.connection.execute(
                """
                INSERT INTO sources (
                  id, project_id, name, type, base_url, auth_mode, enabled,
                  rate_limit_json, compliance_notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    source.id,
                    source.project_id,
                    source.name,
                    source.type,
                    source.base_url,
                    source.auth_mode,
                    1 if source.enabled else 0,
                    _dump(source.rate_limit),
                    source.compliance_notes,
                    source.created_at,
                ),
            )
            self._commit()
            return source
        except sqlite3.IntegrityError:
            row = self.connection.execute(
                "SELECT * FROM sources WHERE project_id = ? AND name = ?",
                (project_id, name),
            ).fetchone()
            if row:
                return _source(row)
            raise

    def list_sources(self, project_id: str) -> list[Source]:
        rows = self.connection.execute(
            "SELECT * FROM sources WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
        return [_source(row) for row in rows]

    def raw_item_exists(
        self,
        *,
        project_id: str,
        source_id: str | None,
        external_id: str | None = None,
        url: str | None = None,
    ) -> bool:
        """Return whether a raw item already exists for one stable identity."""
        if external_id and self._identity_exists(
            "raw_items",
            project_id=project_id,
            source_id=source_id,
            field="external_id",
            value=external_id,
        ):
            return True
        if url and self._identity_exists(
            "raw_items",
            project_id=project_id,
            source_id=source_id,
            field="url",
            value=url,
        ):
            return True
        return False

    def content_item_exists(
        self,
        *,
        project_id: str,
        source_id: str | None,
        raw_item_id: str | None = None,
        canonical_url: str | None = None,
    ) -> bool:
        """Return whether a content item already exists for one stable identity."""
        if raw_item_id and self._identity_exists(
            "content_items",
            project_id=project_id,
            source_id=source_id,
            field="raw_item_id",
            value=raw_item_id,
        ):
            return True
        if canonical_url and self._identity_exists(
            "content_items",
            project_id=project_id,
            source_id=source_id,
            field="canonical_url",
            value=canonical_url,
        ):
            return True
        return False

    def _identity_exists(
        self,
        table: str,
        *,
        project_id: str,
        source_id: str | None,
        field: str,
        value: str,
    ) -> bool:
        if source_id is None:
            sql = f"SELECT 1 FROM {table} WHERE project_id = ? AND source_id IS NULL AND {field} = ? LIMIT 1"
            params: tuple[Any, ...] = (project_id, value)
        else:
            sql = f"SELECT 1 FROM {table} WHERE project_id = ? AND source_id = ? AND {field} = ? LIMIT 1"
            params = (project_id, source_id, value)
        return self.connection.execute(sql, params).fetchone() is not None

    def upsert_watchlist(
        self,
        *,
        project_id: str,
        name: str,
        watchlist_type: str,
        values: list[str],
        active: bool = True,
    ) -> Watchlist:
        timestamp = now_iso()
        normalized_values = _dedupe_values(values)
        self.connection.execute(
            """
            INSERT INTO watchlists (
              id, project_id, name, watchlist_type, values_json, active, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, name) DO UPDATE SET
              watchlist_type = excluded.watchlist_type,
              values_json = excluded.values_json,
              active = excluded.active,
              updated_at = excluded.updated_at
            """,
            (
                new_id("watch"),
                project_id,
                name,
                watchlist_type,
                _dump(normalized_values),
                1 if active else 0,
                timestamp,
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            "SELECT * FROM watchlists WHERE project_id = ? AND name = ?",
            (project_id, name),
        ).fetchone()
        return _watchlist(row)

    def list_watchlists(self, project_id: str, *, active: bool | None = None) -> list[Watchlist]:
        sql = "SELECT * FROM watchlists WHERE project_id = ?"
        params: list[Any] = [project_id]
        if active is not None:
            sql += " AND active = ?"
            params.append(1 if active else 0)
        sql += " ORDER BY watchlist_type, name"
        rows = self.connection.execute(sql, params).fetchall()
        return [_watchlist(row) for row in rows]

    def insert_source_snapshot(
        self,
        *,
        project_id: str,
        snapshot_type: str,
        source_id: str | None = None,
        source_name: str | None = None,
        platform: str | None = None,
        window_start: str | None = None,
        window_end: str | None = None,
        item_count: int = 0,
        cursor: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SourceSnapshot:
        snapshot = SourceSnapshot(
            id=new_id("snap"),
            project_id=project_id,
            source_id=source_id,
            source_name=source_name,
            platform=platform,
            snapshot_type=snapshot_type,
            window_start=window_start,
            window_end=window_end,
            item_count=item_count,
            cursor=cursor,
            metadata=metadata or {},
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO source_snapshots (
              id, project_id, source_id, source_name, platform, snapshot_type,
              window_start, window_end, item_count, cursor, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                snapshot.id,
                snapshot.project_id,
                snapshot.source_id,
                snapshot.source_name,
                snapshot.platform,
                snapshot.snapshot_type,
                snapshot.window_start,
                snapshot.window_end,
                snapshot.item_count,
                snapshot.cursor,
                _dump(snapshot.metadata),
                snapshot.created_at,
            ),
        )
        self._commit()
        return snapshot

    def list_source_snapshots(
        self,
        project_id: str,
        *,
        platform: str | None = None,
        limit: int = 50,
    ) -> list[SourceSnapshot]:
        sql = "SELECT * FROM source_snapshots WHERE project_id = ?"
        params: list[Any] = [project_id]
        if platform:
            sql += " AND platform = ?"
            params.append(platform)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self.connection.execute(sql, params).fetchall()
        return [_source_snapshot(row) for row in rows]

    def insert_raw_item(
        self,
        *,
        project_id: str,
        source_id: str | None,
        external_id: str | None = None,
        url: str | None = None,
        raw_text: str | None = None,
        raw_json: dict[str, Any] | None = None,
        status: str = "ok",
        error_message: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> RawItem:
        raw_item = RawItem(
            id=new_id("raw"),
            project_id=project_id,
            source_id=source_id,
            external_id=external_id,
            url=url,
            raw_text=raw_text,
            raw_json=raw_json or {},
            fetched_at=now_iso(),
            status=status,
            error_message=error_message,
            metadata=metadata or {},
        )
        self.connection.execute(
            """
            INSERT INTO raw_items (
              id, project_id, source_id, external_id, url, raw_text, raw_json,
              raw_html_path, fetched_at, status, error_message, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                raw_item.id,
                raw_item.project_id,
                raw_item.source_id,
                raw_item.external_id,
                raw_item.url,
                raw_item.raw_text,
                _dump(raw_item.raw_json),
                raw_item.raw_html_path,
                raw_item.fetched_at,
                raw_item.status,
                raw_item.error_message,
                _dump(raw_item.metadata),
            ),
        )
        self._commit()
        return raw_item

    def insert_content_item(
        self,
        *,
        project_id: str,
        body_text: str,
        source_id: str | None = None,
        raw_item_id: str | None = None,
        url: str | None = None,
        canonical_url: str | None = None,
        title: str | None = None,
        platform: str | None = None,
        content_type: str | None = None,
        language: str | None = None,
        country: str | None = None,
        published_at: str | None = None,
        author_hash: str | None = None,
        author_public_label: str | None = None,
        engagement: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        duplicate_group_id: str | None = None,
        text_hash: str | None = None,
    ) -> ContentItem:
        item = ContentItem(
            id=new_id("item"),
            project_id=project_id,
            source_id=source_id,
            raw_item_id=raw_item_id,
            url=url,
            canonical_url=canonical_url,
            title=title,
            body_text=body_text,
            platform=platform,
            content_type=content_type,
            language=language,
            country=country,
            published_at=published_at,
            collected_at=now_iso(),
            author_hash=author_hash,
            author_public_label=author_public_label,
            engagement=engagement or {},
            metadata=metadata or {},
            duplicate_group_id=duplicate_group_id,
            text_hash=text_hash,
        )
        self.connection.execute(
            """
            INSERT INTO content_items (
              id, project_id, source_id, raw_item_id, url, canonical_url, title,
              body_text, platform, content_type, language, country, published_at,
              collected_at, author_hash, author_public_label, engagement_json,
              metadata_json, duplicate_group_id, text_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.id,
                item.project_id,
                item.source_id,
                item.raw_item_id,
                item.url,
                item.canonical_url,
                item.title,
                item.body_text,
                item.platform,
                item.content_type,
                item.language,
                item.country,
                item.published_at,
                item.collected_at,
                item.author_hash,
                item.author_public_label,
                _dump(item.engagement),
                _dump(item.metadata),
                item.duplicate_group_id,
                item.text_hash,
            ),
        )
        self._commit()
        return item

    def list_content_items(self, project_id: str) -> list[ContentItem]:
        rows = self.connection.execute(
            "SELECT * FROM content_items WHERE project_id = ? ORDER BY collected_at",
            (project_id,),
        ).fetchall()
        return [_content_item(row) for row in rows]

    def update_content_item_normalization(
        self,
        item_id: str,
        *,
        body_text: str | None = None,
        canonical_url: str | None = None,
        language: str | None = None,
        duplicate_group_id: str | None = None,
        text_hash: str | None = None,
    ) -> None:
        self.connection.execute(
            """
            UPDATE content_items
            SET body_text = COALESCE(?, body_text),
                canonical_url = COALESCE(?, canonical_url),
                language = COALESCE(?, language),
                duplicate_group_id = COALESCE(?, duplicate_group_id),
                text_hash = COALESCE(?, text_hash)
            WHERE id = ?
            """,
            (body_text, canonical_url, language, duplicate_group_id, text_hash, item_id),
        )
        self._commit()

    def upsert_embedding(
        self,
        *,
        project_id: str,
        content_item_id: str,
        provider_name: str,
        model_name: str,
        vector: list[float],
        text_hash: str | None = None,
    ) -> Embedding:
        embedding = Embedding(
            id=new_id("emb"),
            project_id=project_id,
            content_item_id=content_item_id,
            provider_name=provider_name,
            model_name=model_name,
            dimension=len(vector),
            vector=vector,
            text_hash=text_hash,
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO embeddings (
              id, project_id, content_item_id, provider_name, model_name,
              dimension, vector_json, text_hash, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(content_item_id, provider_name, model_name) DO UPDATE SET
              project_id = excluded.project_id,
              dimension = excluded.dimension,
              vector_json = excluded.vector_json,
              text_hash = excluded.text_hash,
              created_at = excluded.created_at
            """,
            (
                embedding.id,
                embedding.project_id,
                embedding.content_item_id,
                embedding.provider_name,
                embedding.model_name,
                embedding.dimension,
                _dump(embedding.vector),
                embedding.text_hash,
                embedding.created_at,
            ),
        )
        self._commit()
        row = self.connection.execute(
            """
            SELECT * FROM embeddings
            WHERE content_item_id = ? AND provider_name = ? AND model_name = ?
            """,
            (content_item_id, provider_name, model_name),
        ).fetchone()
        return _embedding(row)

    def list_embeddings(
        self,
        project_id: str,
        *,
        provider_name: str | None = None,
        model_name: str | None = None,
    ) -> list[Embedding]:
        sql = "SELECT * FROM embeddings WHERE project_id = ?"
        params: list[Any] = [project_id]
        if provider_name:
            sql += " AND provider_name = ?"
            params.append(provider_name)
        if model_name:
            sql += " AND model_name = ?"
            params.append(model_name)
        sql += " ORDER BY created_at"
        rows = self.connection.execute(sql, params).fetchall()
        return [_embedding(row) for row in rows]

    def insert_insight(
        self,
        *,
        project_id: str,
        insight_type: str,
        text: str,
        evidence_item_ids: list[str],
        summary: str | None = None,
        sentiment: str | None = None,
        confidence: float = 0.5,
        score: float = 0,
        claim_risk: str = "low",
        proof_needed: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> Insight:
        insight = Insight(
            id=new_id("ins"),
            project_id=project_id,
            insight_type=insight_type,
            text=text,
            summary=summary,
            sentiment=sentiment,
            confidence=confidence,
            score=score,
            claim_risk=claim_risk,
            proof_needed=proof_needed,
            evidence_item_ids=evidence_item_ids,
            metadata=metadata or {},
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO insights (
              id, project_id, insight_type, text, summary, sentiment, confidence,
              score, claim_risk, proof_needed, evidence_item_ids_json,
              metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                insight.id,
                insight.project_id,
                insight.insight_type,
                insight.text,
                insight.summary,
                insight.sentiment,
                insight.confidence,
                insight.score,
                insight.claim_risk,
                insight.proof_needed,
                _dump(insight.evidence_item_ids),
                _dump(insight.metadata),
                insight.created_at,
            ),
        )
        self._commit()
        return insight

    def list_insights(self, project_id: str) -> list[Insight]:
        rows = self.connection.execute(
            "SELECT * FROM insights WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
        return [_insight(row) for row in rows]

    def insert_topic(
        self,
        *,
        project_id: str,
        label: str,
        item_ids: list[str],
        keywords: list[str] | None = None,
        summary: str | None = None,
        sentiment: dict[str, Any] | None = None,
        source_distribution: dict[str, Any] | None = None,
    ) -> Topic:
        topic = Topic(
            id=new_id("topic"),
            project_id=project_id,
            label=label,
            summary=summary,
            keywords=keywords or [],
            item_ids=item_ids,
            sentiment=sentiment or {},
            source_distribution=source_distribution or {},
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO topics (
              id, project_id, label, summary, keywords_json, item_ids_json,
              sentiment_json, source_distribution_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                topic.id,
                topic.project_id,
                topic.label,
                topic.summary,
                _dump(topic.keywords),
                _dump(topic.item_ids),
                _dump(topic.sentiment),
                _dump(topic.source_distribution),
                topic.created_at,
            ),
        )
        self._commit()
        return topic

    def list_topics(self, project_id: str) -> list[Topic]:
        rows = self.connection.execute(
            "SELECT * FROM topics WHERE project_id = ? ORDER BY created_at",
            (project_id,),
        ).fetchall()
        return [_topic(row) for row in rows]

    def upsert_content_item_feature(
        self,
        *,
        project_id: str,
        content_item_id: str,
        platform: str | None = None,
        external_id: str | None = None,
        creator_hash: str | None = None,
        creator_label: str | None = None,
        language: str | None = None,
        country: str | None = None,
        location_name: str | None = None,
        location_country: str | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        sound_id: str | None = None,
        sound_name: str | None = None,
        media_type: str | None = None,
        format: str | None = None,
        duration_seconds: float | None = None,
        engagement_score: float = 0,
        published_at: str | None = None,
        collected_at: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ContentItemFeature:
        timestamp = now_iso()
        feature_id = new_id("feat")
        self.connection.execute(
            """
            INSERT INTO content_item_features (
              id, project_id, content_item_id, platform, external_id, creator_hash,
              creator_label, language, country, location_name, location_country,
              latitude, longitude, sound_id, sound_name, media_type, format,
              duration_seconds, engagement_score, published_at, collected_at,
              metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(content_item_id) DO UPDATE SET
              platform = excluded.platform,
              external_id = excluded.external_id,
              creator_hash = excluded.creator_hash,
              creator_label = excluded.creator_label,
              language = excluded.language,
              country = excluded.country,
              location_name = excluded.location_name,
              location_country = excluded.location_country,
              latitude = excluded.latitude,
              longitude = excluded.longitude,
              sound_id = excluded.sound_id,
              sound_name = excluded.sound_name,
              media_type = excluded.media_type,
              format = excluded.format,
              duration_seconds = excluded.duration_seconds,
              engagement_score = excluded.engagement_score,
              published_at = excluded.published_at,
              collected_at = excluded.collected_at,
              metadata_json = excluded.metadata_json
            """,
            (
                feature_id,
                project_id,
                content_item_id,
                platform,
                external_id,
                creator_hash,
                creator_label,
                language,
                country,
                location_name,
                location_country,
                latitude,
                longitude,
                sound_id,
                sound_name,
                media_type,
                format,
                duration_seconds,
                engagement_score,
                published_at,
                collected_at,
                _dump(metadata or {}),
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            "SELECT * FROM content_item_features WHERE content_item_id = ?",
            (content_item_id,),
        ).fetchone()
        return _content_item_feature(row)

    def list_content_item_features(self, project_id: str) -> list[ContentItemFeature]:
        rows = self.connection.execute(
            "SELECT * FROM content_item_features WHERE project_id = ? ORDER BY collected_at",
            (project_id,),
        ).fetchall()
        return [_content_item_feature(row) for row in rows]

    def replace_content_item_entities(
        self,
        *,
        project_id: str,
        content_item_id: str,
        entities: list[dict[str, Any]],
    ) -> list[ContentItemEntity]:
        self.connection.execute(
            "DELETE FROM content_item_entities WHERE content_item_id = ?",
            (content_item_id,),
        )
        timestamp = now_iso()
        stored: list[ContentItemEntity] = []
        for entity in entities:
            entity_id = new_id("ent")
            self.connection.execute(
                """
                INSERT OR IGNORE INTO content_item_entities (
                  id, project_id, content_item_id, entity_type, value,
                  normalized_value, source, confidence, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entity_id,
                    project_id,
                    content_item_id,
                    entity["entity_type"],
                    entity["value"],
                    entity["normalized_value"],
                    entity.get("source") or "deterministic",
                    float(entity.get("confidence", 1)),
                    _dump(entity.get("metadata") or {}),
                    timestamp,
                ),
            )
        self._commit()
        rows = self.connection.execute(
            "SELECT * FROM content_item_entities WHERE content_item_id = ? ORDER BY entity_type, value",
            (content_item_id,),
        ).fetchall()
        stored.extend(_content_item_entity(row) for row in rows)
        return stored

    def list_content_item_entities(
        self,
        project_id: str,
        *,
        entity_type: str | None = None,
    ) -> list[ContentItemEntity]:
        if entity_type:
            rows = self.connection.execute(
                """
                SELECT * FROM content_item_entities
                WHERE project_id = ? AND entity_type = ?
                ORDER BY entity_type, normalized_value
                """,
                (project_id, entity_type),
            ).fetchall()
        else:
            rows = self.connection.execute(
                """
                SELECT * FROM content_item_entities
                WHERE project_id = ?
                ORDER BY entity_type, normalized_value
                """,
                (project_id,),
            ).fetchall()
        return [_content_item_entity(row) for row in rows]

    def replace_item_relations(
        self,
        *,
        project_id: str,
        source_content_item_id: str,
        relations: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        self.connection.execute(
            "DELETE FROM item_relations WHERE source_content_item_id = ?",
            (source_content_item_id,),
        )
        timestamp = now_iso()
        for relation in relations:
            self.connection.execute(
                """
                INSERT INTO item_relations (
                  id, project_id, source_content_item_id, target_content_item_id,
                  relation_type, source_external_id, target_external_id, platform,
                  confidence, observed_at, metadata_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id("rel"),
                    project_id,
                    source_content_item_id,
                    relation.get("target_content_item_id"),
                    relation["relation_type"],
                    relation.get("source_external_id"),
                    relation.get("target_external_id"),
                    relation.get("platform"),
                    float(relation.get("confidence", 0.5)),
                    relation.get("observed_at"),
                    _dump(relation.get("metadata") or {}),
                    timestamp,
                ),
            )
        self._commit()
        return self.list_item_relations(project_id)

    def list_item_relations(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM item_relations WHERE project_id = ? ORDER BY observed_at",
            (project_id,),
        ).fetchall()
        return [dict(row) | {"metadata": _load(row["metadata_json"], {})} for row in rows]

    def upsert_trend_candidate(
        self,
        *,
        project_id: str,
        candidate_type: str,
        label: str,
        normalized_label: str,
        evidence_item_ids: list[str],
        entity_ids: list[str] | None = None,
        status: str = "active",
        first_seen: str | None = None,
        last_seen: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TrendCandidate:
        timestamp = now_iso()
        candidate_id = new_id("trend")
        self.connection.execute(
            """
            INSERT INTO trend_candidates (
              id, project_id, candidate_type, label, normalized_label,
              evidence_item_ids_json, entity_ids_json, status, first_seen,
              last_seen, metadata_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, candidate_type, normalized_label) DO UPDATE SET
              label = excluded.label,
              evidence_item_ids_json = excluded.evidence_item_ids_json,
              entity_ids_json = excluded.entity_ids_json,
              status = excluded.status,
              first_seen = excluded.first_seen,
              last_seen = excluded.last_seen,
              metadata_json = excluded.metadata_json,
              updated_at = excluded.updated_at
            """,
            (
                candidate_id,
                project_id,
                candidate_type,
                label,
                normalized_label,
                _dump(sorted(set(evidence_item_ids))),
                _dump(sorted(set(entity_ids or []))),
                status,
                first_seen,
                last_seen,
                _dump(metadata or {}),
                timestamp,
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            """
            SELECT * FROM trend_candidates
            WHERE project_id = ? AND candidate_type = ? AND normalized_label = ?
            """,
            (project_id, candidate_type, normalized_label),
        ).fetchone()
        return _trend_candidate(row)

    def list_trend_candidates(self, project_id: str) -> list[TrendCandidate]:
        rows = self.connection.execute(
            "SELECT * FROM trend_candidates WHERE project_id = ? ORDER BY updated_at DESC",
            (project_id,),
        ).fetchall()
        return [_trend_candidate(row) for row in rows]

    def get_trend_candidate(self, candidate_id: str) -> TrendCandidate | None:
        row = self.connection.execute(
            "SELECT * FROM trend_candidates WHERE id = ?",
            (candidate_id,),
        ).fetchone()
        return _trend_candidate(row) if row else None

    def upsert_trend_observation(
        self,
        *,
        project_id: str,
        candidate_id: str,
        window_start: str,
        window_end: str,
        bucket: str,
        mention_count: int,
        unique_creators: int,
        total_engagement: float,
        mention_velocity: float,
        engagement_velocity: float,
        acceleration: float,
        growth_score: float,
        source_spread: float,
        creator_spread: float,
        geo_spread: float,
        novelty_score: float,
        confidence: float,
        components: dict[str, Any],
    ) -> TrendObservation:
        timestamp = now_iso()
        observation_id = new_id("obs")
        self.connection.execute(
            """
            INSERT INTO trend_observations (
              id, project_id, candidate_id, window_start, window_end, bucket,
              mention_count, unique_creators, total_engagement, mention_velocity,
              engagement_velocity, acceleration, growth_score, source_spread,
              creator_spread, geo_spread, novelty_score, confidence,
              components_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(candidate_id, window_start, window_end, bucket) DO UPDATE SET
              mention_count = excluded.mention_count,
              unique_creators = excluded.unique_creators,
              total_engagement = excluded.total_engagement,
              mention_velocity = excluded.mention_velocity,
              engagement_velocity = excluded.engagement_velocity,
              acceleration = excluded.acceleration,
              growth_score = excluded.growth_score,
              source_spread = excluded.source_spread,
              creator_spread = excluded.creator_spread,
              geo_spread = excluded.geo_spread,
              novelty_score = excluded.novelty_score,
              confidence = excluded.confidence,
              components_json = excluded.components_json,
              created_at = excluded.created_at
            """,
            (
                observation_id,
                project_id,
                candidate_id,
                window_start,
                window_end,
                bucket,
                mention_count,
                unique_creators,
                total_engagement,
                mention_velocity,
                engagement_velocity,
                acceleration,
                growth_score,
                source_spread,
                creator_spread,
                geo_spread,
                novelty_score,
                confidence,
                _dump(components),
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            """
            SELECT * FROM trend_observations
            WHERE candidate_id = ? AND window_start = ? AND window_end = ? AND bucket = ?
            """,
            (candidate_id, window_start, window_end, bucket),
        ).fetchone()
        return _trend_observation(row)

    def list_trend_observations(
        self,
        project_id: str,
        *,
        candidate_id: str | None = None,
    ) -> list[TrendObservation]:
        if candidate_id:
            rows = self.connection.execute(
                """
                SELECT * FROM trend_observations
                WHERE project_id = ? AND candidate_id = ?
                ORDER BY window_start
                """,
                (project_id, candidate_id),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM trend_observations WHERE project_id = ? ORDER BY window_start",
                (project_id,),
            ).fetchall()
        return [_trend_observation(row) for row in rows]

    def upsert_origin_candidate(
        self,
        *,
        project_id: str,
        candidate_id: str,
        content_item_id: str,
        origin_type: str,
        origin_rank: int,
        confidence: float,
        reason: str,
        first_seen_at: str | None = None,
        published_at: str | None = None,
        evidence: dict[str, Any] | None = None,
    ) -> OriginCandidate:
        timestamp = now_iso()
        origin_id = new_id("orig")
        self.connection.execute(
            """
            INSERT INTO origin_candidates (
              id, project_id, candidate_id, content_item_id, origin_type,
              origin_rank, confidence, reason, first_seen_at, published_at,
              evidence_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(candidate_id, content_item_id, origin_type) DO UPDATE SET
              origin_rank = excluded.origin_rank,
              confidence = excluded.confidence,
              reason = excluded.reason,
              first_seen_at = excluded.first_seen_at,
              published_at = excluded.published_at,
              evidence_json = excluded.evidence_json,
              created_at = excluded.created_at
            """,
            (
                origin_id,
                project_id,
                candidate_id,
                content_item_id,
                origin_type,
                origin_rank,
                confidence,
                reason,
                first_seen_at,
                published_at,
                _dump(evidence or {}),
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            """
            SELECT * FROM origin_candidates
            WHERE candidate_id = ? AND content_item_id = ? AND origin_type = ?
            """,
            (candidate_id, content_item_id, origin_type),
        ).fetchone()
        return _origin_candidate(row)

    def list_origin_candidates(
        self,
        project_id: str,
        *,
        candidate_id: str | None = None,
    ) -> list[OriginCandidate]:
        if candidate_id:
            rows = self.connection.execute(
                """
                SELECT * FROM origin_candidates
                WHERE project_id = ? AND candidate_id = ?
                ORDER BY origin_rank, confidence DESC
                """,
                (project_id, candidate_id),
            ).fetchall()
        else:
            rows = self.connection.execute(
                """
                SELECT * FROM origin_candidates
                WHERE project_id = ?
                ORDER BY origin_rank, confidence DESC
                """,
                (project_id,),
            ).fetchall()
        return [_origin_candidate(row) for row in rows]

    def clear_origin_candidates(self, project_id: str) -> None:
        self.connection.execute("DELETE FROM origin_candidates WHERE project_id = ?", (project_id,))
        self._commit()

    def clear_scores(
        self,
        project_id: str,
        *,
        target_type: str | None = None,
        score_names: set[str] | None = None,
    ) -> None:
        if target_type and score_names:
            placeholders = ", ".join("?" for _ in score_names)
            self.connection.execute(
                f"""
                DELETE FROM scores
                WHERE project_id = ? AND target_type = ? AND score_name IN ({placeholders})
                """,
                (project_id, target_type, *sorted(score_names)),
            )
        elif target_type:
            self.connection.execute(
                "DELETE FROM scores WHERE project_id = ? AND target_type = ?",
                (project_id, target_type),
            )
        else:
            self.connection.execute("DELETE FROM scores WHERE project_id = ?", (project_id,))
        self._commit()

    def clear_graph_edges_by_prefix(self, project_id: str, edge_type_prefix: str) -> None:
        self.connection.execute(
            "DELETE FROM graph_edges WHERE project_id = ? AND edge_type LIKE ?",
            (project_id, f"{edge_type_prefix}%"),
        )
        self._commit()

    def upsert_pipeline_checkpoint(
        self,
        *,
        project_id: str,
        pipeline_name: str,
        stage: str,
        status: str,
        last_cursor: str | None = None,
        processed_count: int = 0,
        total_count: int = 0,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        timestamp = now_iso()
        self.connection.execute(
            """
            INSERT INTO pipeline_checkpoints (
              id, project_id, pipeline_name, stage, status, last_cursor,
              processed_count, total_count, metadata_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, pipeline_name, stage) DO UPDATE SET
              status = excluded.status,
              last_cursor = excluded.last_cursor,
              processed_count = excluded.processed_count,
              total_count = excluded.total_count,
              metadata_json = excluded.metadata_json,
              updated_at = excluded.updated_at
            """,
            (
                new_id("chk"),
                project_id,
                pipeline_name,
                stage,
                status,
                last_cursor,
                processed_count,
                total_count,
                _dump(metadata or {}),
                timestamp,
            ),
        )
        self._commit()

    def get_pipeline_checkpoint(
        self,
        *,
        project_id: str,
        pipeline_name: str,
        stage: str,
    ) -> dict[str, Any] | None:
        row = self.connection.execute(
            """
            SELECT * FROM pipeline_checkpoints
            WHERE project_id = ? AND pipeline_name = ? AND stage = ?
            """,
            (project_id, pipeline_name, stage),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "project_id": row["project_id"],
            "pipeline_name": row["pipeline_name"],
            "stage": row["stage"],
            "status": row["status"],
            "last_cursor": row["last_cursor"],
            "processed_count": row["processed_count"],
            "total_count": row["total_count"],
            "metadata": _load(row["metadata_json"], {}),
            "updated_at": row["updated_at"],
        }

    def upsert_viral_schedule(
        self,
        *,
        project_id: str,
        name: str,
        bucket: str = "day",
        interval_seconds: int = 86400,
        graph_type: str = "gexf",
        active: bool = True,
        next_run_at: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ViralSchedule:
        timestamp = now_iso()
        self.connection.execute(
            """
            INSERT INTO viral_schedules (
              id, project_id, name, bucket, interval_seconds, graph_type, active,
              next_run_at, metadata_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(project_id, name) DO UPDATE SET
              bucket = excluded.bucket,
              interval_seconds = excluded.interval_seconds,
              graph_type = excluded.graph_type,
              active = excluded.active,
              next_run_at = excluded.next_run_at,
              metadata_json = excluded.metadata_json,
              updated_at = excluded.updated_at
            """,
            (
                new_id("sched"),
                project_id,
                name,
                bucket,
                interval_seconds,
                graph_type,
                1 if active else 0,
                next_run_at,
                _dump(metadata or {}),
                timestamp,
                timestamp,
            ),
        )
        self._commit()
        row = self.connection.execute(
            "SELECT * FROM viral_schedules WHERE project_id = ? AND name = ?",
            (project_id, name),
        ).fetchone()
        return _viral_schedule(row)

    def list_viral_schedules(self, project_id: str | None = None) -> list[ViralSchedule]:
        if project_id:
            rows = self.connection.execute(
                "SELECT * FROM viral_schedules WHERE project_id = ? ORDER BY name",
                (project_id,),
            ).fetchall()
        else:
            rows = self.connection.execute("SELECT * FROM viral_schedules ORDER BY project_id, name").fetchall()
        return [_viral_schedule(row) for row in rows]

    def list_due_viral_schedules(self, *, now: str | None = None, limit: int = 20) -> list[ViralSchedule]:
        timestamp = now or now_iso()
        rows = self.connection.execute(
            """
            SELECT * FROM viral_schedules
            WHERE active = 1 AND (next_run_at IS NULL OR next_run_at <= ?)
            ORDER BY COALESCE(next_run_at, created_at)
            LIMIT ?
            """,
            (timestamp, limit),
        ).fetchall()
        return [_viral_schedule(row) for row in rows]

    def acquire_due_viral_schedules(
        self,
        *,
        now: str | None = None,
        limit: int = 20,
        lease_seconds: int = 900,
    ) -> list[ViralSchedule]:
        """Claim due schedules by leasing their next run window."""
        if lease_seconds < 1:
            raise ValueError("lease_seconds must be positive")
        timestamp = now or now_iso()
        lease_until = _add_seconds_iso(timestamp, lease_seconds)
        lease_owner = new_id("lease")
        claimed: list[ViralSchedule] = []
        try:
            rows = self.connection.execute(
                """
                SELECT * FROM viral_schedules
                WHERE active = 1 AND (next_run_at IS NULL OR next_run_at <= ?)
                ORDER BY COALESCE(next_run_at, created_at)
                LIMIT ?
                """,
                (timestamp, limit),
            ).fetchall()
            for row in rows:
                metadata = _load(row["metadata_json"], {})
                metadata["lease"] = {
                    "owner": lease_owner,
                    "claimed_at": timestamp,
                    "lease_until": lease_until,
                }
                cursor = self.connection.execute(
                    """
                    UPDATE viral_schedules
                    SET next_run_at = ?,
                        metadata_json = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND active = 1
                      AND (next_run_at IS NULL OR next_run_at <= ?)
                    """,
                    (lease_until, _dump(metadata), timestamp, row["id"], timestamp),
                )
                if cursor.rowcount != 1:
                    continue
                claimed_row = self.connection.execute(
                    "SELECT * FROM viral_schedules WHERE id = ?",
                    (row["id"],),
                ).fetchone()
                if claimed_row:
                    claimed.append(_viral_schedule(claimed_row))
            self._commit()
        except Exception:
            self.connection.rollback()
            raise
        return claimed

    def mark_viral_schedule_run(
        self,
        schedule_id: str,
        *,
        job_id: str,
        last_run_at: str,
        next_run_at: str,
    ) -> ViralSchedule | None:
        timestamp = now_iso()
        self.connection.execute(
            """
            UPDATE viral_schedules
            SET last_run_at = ?,
                next_run_at = ?,
                last_job_id = ?,
                iterations_run = iterations_run + 1,
                updated_at = ?
            WHERE id = ?
            """,
            (last_run_at, next_run_at, job_id, timestamp, schedule_id),
        )
        self._commit()
        row = self.connection.execute("SELECT * FROM viral_schedules WHERE id = ?", (schedule_id,)).fetchone()
        return _viral_schedule(row) if row else None

    def mark_viral_schedule_job(self, schedule_id: str, *, job_id: str) -> ViralSchedule | None:
        timestamp = now_iso()
        self.connection.execute(
            """
            UPDATE viral_schedules
            SET last_job_id = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (job_id, timestamp, schedule_id),
        )
        self._commit()
        row = self.connection.execute("SELECT * FROM viral_schedules WHERE id = ?", (schedule_id,)).fetchone()
        return _viral_schedule(row) if row else None

    def insert_score(
        self,
        *,
        project_id: str,
        target_type: str,
        target_id: str,
        score_name: str,
        score_value: float,
        components: dict[str, Any],
        explanation: str,
    ) -> Score:
        score = Score(
            id=new_id("score"),
            project_id=project_id,
            target_type=target_type,
            target_id=target_id,
            score_name=score_name,
            score_value=score_value,
            components=components,
            explanation=explanation,
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO scores (
              id, project_id, target_type, target_id, score_name, score_value,
              components_json, explanation, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                score.id,
                score.project_id,
                score.target_type,
                score.target_id,
                score.score_name,
                score.score_value,
                _dump(score.components),
                score.explanation,
                score.created_at,
            ),
        )
        self._commit()
        return score

    def list_scores(self, project_id: str) -> list[Score]:
        rows = self.connection.execute(
            "SELECT * FROM scores WHERE project_id = ? ORDER BY score_value DESC",
            (project_id,),
        ).fetchall()
        return [_score(row) for row in rows]

    def insert_report(
        self,
        *,
        project_id: str,
        report_type: str,
        title: str,
        markdown: str,
        json_payload: dict[str, Any],
    ) -> Report:
        report = Report(
            id=new_id("report"),
            project_id=project_id,
            report_type=report_type,
            title=title,
            markdown=markdown,
            json_payload=json_payload,
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO reports (
              id, project_id, report_type, title, markdown, json_payload, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report.id,
                report.project_id,
                report.report_type,
                report.title,
                report.markdown,
                _dump(report.json_payload),
                report.created_at,
            ),
        )
        self._commit()
        return report

    def get_report(self, report_id: str) -> Report | None:
        row = self.connection.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return _report(row) if row else None

    def list_reports(self, project_id: str) -> list[Report]:
        rows = self.connection.execute(
            "SELECT * FROM reports WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()
        return [_report(row) for row in rows]

    def create_job(
        self,
        *,
        job_type: str,
        project_id: str | None = None,
        input_data: dict[str, Any] | None = None,
        progress_total: int = 0,
        message: str | None = None,
        resumable: bool = True,
    ) -> Job:
        job = Job(
            id=new_id("job"),
            project_id=project_id,
            job_type=job_type,
            status="queued",
            progress_total=progress_total,
            message=message,
            resumable=resumable,
            input=input_data or {},
            created_at=now_iso(),
        )
        self.connection.execute(
            """
            INSERT INTO jobs (
              id, project_id, job_type, status, progress_current, progress_total,
              eta_seconds, message, resumable, input_json, output_json,
              error_message, created_at, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                job.id,
                job.project_id,
                job.job_type,
                job.status,
                job.progress_current,
                job.progress_total,
                job.eta_seconds,
                job.message,
                1 if job.resumable else 0,
                _dump(job.input),
                _dump(job.output),
                job.error_message,
                job.created_at,
                job.started_at,
                job.finished_at,
            ),
        )
        self._commit()
        return job

    def update_job(
        self,
        job_id: str,
        *,
        status: str | None = None,
        progress_current: int | None = None,
        progress_total: int | None = None,
        eta_seconds: float | None = None,
        message: str | None = None,
        output_data: dict[str, Any] | None = None,
        error_message: str | None = None,
    ) -> Job | None:
        row = self.connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if not row:
            return None
        current = _job(row)
        next_status = status or current.status
        started_at = current.started_at
        finished_at = current.finished_at
        timestamp = now_iso()
        if next_status == "running" and not started_at:
            started_at = timestamp
        if next_status == "running":
            finished_at = None
        if next_status in {"succeeded", "failed", "cancelled"} and not finished_at:
            finished_at = timestamp
        self.connection.execute(
            """
            UPDATE jobs
            SET status = ?,
                progress_current = COALESCE(?, progress_current),
                progress_total = COALESCE(?, progress_total),
                eta_seconds = ?,
                message = COALESCE(?, message),
                output_json = COALESCE(?, output_json),
                error_message = ?,
                started_at = ?,
                finished_at = ?
            WHERE id = ?
            """,
            (
                next_status,
                progress_current,
                progress_total,
                eta_seconds,
                message,
                _dump(output_data) if output_data is not None else None,
                error_message,
                started_at,
                finished_at,
                job_id,
            ),
        )
        self._commit()
        row = self.connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _job(row) if row else None

    def get_job(self, job_id: str) -> Job | None:
        row = self.connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _job(row) if row else None

    def list_jobs(self, project_id: str | None = None, *, limit: int = 20) -> list[Job]:
        if project_id:
            rows = self.connection.execute(
                "SELECT * FROM jobs WHERE project_id = ? ORDER BY created_at DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [_job(row) for row in rows]

    def clear_analysis_outputs(self, project_id: str) -> None:
        """Remove derived analysis data so repeated analysis runs stay readable."""
        for table in ("scores", "topics", "insights", "graph_edges", "graph_nodes"):
            self.connection.execute(f"DELETE FROM {table} WHERE project_id = ?", (project_id,))
        self._commit()

    def insert_graph_node(
        self,
        *,
        project_id: str,
        node_type: str,
        label: str,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        normalized = label.strip().lower()
        row = self.connection.execute(
            """
            SELECT id FROM graph_nodes
            WHERE project_id = ? AND node_type = ? AND normalized_label = ?
            """,
            (project_id, node_type, normalized),
        ).fetchone()
        if row:
            return str(row["id"])
        node_id = new_id("node")
        self.connection.execute(
            """
            INSERT INTO graph_nodes (id, project_id, node_type, label, normalized_label, metadata_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (node_id, project_id, node_type, label, normalized, _dump(metadata or {})),
        )
        self._commit()
        return node_id

    def insert_graph_edge(
        self,
        *,
        project_id: str,
        source_node_id: str,
        target_node_id: str,
        edge_type: str,
        weight: float = 1,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        edge_id = new_id("edge")
        timestamp = now_iso()
        self.connection.execute(
            """
            INSERT INTO graph_edges (
              id, project_id, source_node_id, target_node_id, edge_type, weight,
              first_seen, last_seen, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                edge_id,
                project_id,
                source_node_id,
                target_node_id,
                edge_type,
                weight,
                timestamp,
                timestamp,
                _dump(metadata or {}),
            ),
        )
        self._commit()
        return edge_id

    def list_graph_nodes(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM graph_nodes WHERE project_id = ? ORDER BY label",
            (project_id,),
        ).fetchall()
        return [dict(row) | {"metadata": _load(row["metadata_json"], {})} for row in rows]

    def list_graph_edges(self, project_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM graph_edges WHERE project_id = ? ORDER BY first_seen",
            (project_id,),
        ).fetchall()
        return [dict(row) | {"metadata": _load(row["metadata_json"], {})} for row in rows]


def _dump(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def _load(value: str | None, default: Any) -> Any:
    if not value:
        return default
    return json.loads(value)


def _dedupe_values(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        normalized = value.strip()
        if not normalized or normalized.casefold() in seen:
            continue
        seen.add(normalized.casefold())
        result.append(normalized)
    return result


def _project(row: sqlite3.Row) -> Project:
    return Project(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        country=row["country"],
        target_audience=row["target_audience"],
        brand_rules=_load(row["brand_rules_json"], {}),
        claim_rules=_load(row["claim_rules_json"], {}),
        scoring_weights=_load(row["scoring_weights_json"], {}),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _source(row: sqlite3.Row) -> Source:
    return Source(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        type=row["type"],
        base_url=row["base_url"],
        auth_mode=row["auth_mode"],
        enabled=bool(row["enabled"]),
        rate_limit=_load(row["rate_limit_json"], {}),
        compliance_notes=row["compliance_notes"],
        created_at=row["created_at"],
    )


def _watchlist(row: sqlite3.Row) -> Watchlist:
    return Watchlist(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        watchlist_type=row["watchlist_type"],
        values=_load(row["values_json"], []),
        active=bool(row["active"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _source_snapshot(row: sqlite3.Row) -> SourceSnapshot:
    return SourceSnapshot(
        id=row["id"],
        project_id=row["project_id"],
        source_id=row["source_id"],
        source_name=row["source_name"],
        platform=row["platform"],
        snapshot_type=row["snapshot_type"],
        window_start=row["window_start"],
        window_end=row["window_end"],
        item_count=row["item_count"],
        cursor=row["cursor"],
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
    )


def _content_item(row: sqlite3.Row) -> ContentItem:
    return ContentItem(
        id=row["id"],
        project_id=row["project_id"],
        source_id=row["source_id"],
        raw_item_id=row["raw_item_id"],
        url=row["url"],
        canonical_url=row["canonical_url"],
        title=row["title"],
        body_text=row["body_text"],
        platform=row["platform"],
        content_type=row["content_type"],
        language=row["language"],
        country=row["country"],
        published_at=row["published_at"],
        collected_at=row["collected_at"],
        author_hash=row["author_hash"],
        author_public_label=row["author_public_label"],
        engagement=_load(row["engagement_json"], {}),
        metadata=_load(row["metadata_json"], {}),
        duplicate_group_id=row["duplicate_group_id"],
        text_hash=row["text_hash"],
    )


def _insight(row: sqlite3.Row) -> Insight:
    return Insight(
        id=row["id"],
        project_id=row["project_id"],
        insight_type=row["insight_type"],
        text=row["text"],
        summary=row["summary"],
        sentiment=row["sentiment"],
        confidence=row["confidence"],
        score=row["score"],
        claim_risk=row["claim_risk"],
        proof_needed=row["proof_needed"],
        evidence_item_ids=_load(row["evidence_item_ids_json"], []),
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
    )


def _embedding(row: sqlite3.Row) -> Embedding:
    return Embedding(
        id=row["id"],
        project_id=row["project_id"],
        content_item_id=row["content_item_id"],
        provider_name=row["provider_name"],
        model_name=row["model_name"],
        dimension=row["dimension"],
        vector=_load(row["vector_json"], []),
        text_hash=row["text_hash"],
        created_at=row["created_at"],
    )


def _topic(row: sqlite3.Row) -> Topic:
    return Topic(
        id=row["id"],
        project_id=row["project_id"],
        label=row["label"],
        summary=row["summary"],
        keywords=_load(row["keywords_json"], []),
        item_ids=_load(row["item_ids_json"], []),
        sentiment=_load(row["sentiment_json"], {}),
        source_distribution=_load(row["source_distribution_json"], {}),
        created_at=row["created_at"],
    )


def _content_item_feature(row: sqlite3.Row) -> ContentItemFeature:
    return ContentItemFeature(
        id=row["id"],
        project_id=row["project_id"],
        content_item_id=row["content_item_id"],
        platform=row["platform"],
        external_id=row["external_id"],
        creator_hash=row["creator_hash"],
        creator_label=row["creator_label"],
        language=row["language"],
        country=row["country"],
        location_name=row["location_name"],
        location_country=row["location_country"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        sound_id=row["sound_id"],
        sound_name=row["sound_name"],
        media_type=row["media_type"],
        format=row["format"],
        duration_seconds=row["duration_seconds"],
        engagement_score=row["engagement_score"],
        published_at=row["published_at"],
        collected_at=row["collected_at"],
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
    )


def _content_item_entity(row: sqlite3.Row) -> ContentItemEntity:
    return ContentItemEntity(
        id=row["id"],
        project_id=row["project_id"],
        content_item_id=row["content_item_id"],
        entity_type=row["entity_type"],
        value=row["value"],
        normalized_value=row["normalized_value"],
        source=row["source"],
        confidence=row["confidence"],
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
    )


def _trend_candidate(row: sqlite3.Row) -> TrendCandidate:
    return TrendCandidate(
        id=row["id"],
        project_id=row["project_id"],
        candidate_type=row["candidate_type"],
        label=row["label"],
        normalized_label=row["normalized_label"],
        evidence_item_ids=_load(row["evidence_item_ids_json"], []),
        entity_ids=_load(row["entity_ids_json"], []),
        status=row["status"],
        first_seen=row["first_seen"],
        last_seen=row["last_seen"],
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _trend_observation(row: sqlite3.Row) -> TrendObservation:
    return TrendObservation(
        id=row["id"],
        project_id=row["project_id"],
        candidate_id=row["candidate_id"],
        window_start=row["window_start"],
        window_end=row["window_end"],
        bucket=row["bucket"],
        mention_count=row["mention_count"],
        unique_creators=row["unique_creators"],
        total_engagement=row["total_engagement"],
        mention_velocity=row["mention_velocity"],
        engagement_velocity=row["engagement_velocity"],
        acceleration=row["acceleration"],
        growth_score=row["growth_score"],
        source_spread=row["source_spread"],
        creator_spread=row["creator_spread"],
        geo_spread=row["geo_spread"],
        novelty_score=row["novelty_score"],
        confidence=row["confidence"],
        components=_load(row["components_json"], {}),
        created_at=row["created_at"],
    )


def _origin_candidate(row: sqlite3.Row) -> OriginCandidate:
    return OriginCandidate(
        id=row["id"],
        project_id=row["project_id"],
        candidate_id=row["candidate_id"],
        content_item_id=row["content_item_id"],
        origin_type=row["origin_type"],
        origin_rank=row["origin_rank"],
        confidence=row["confidence"],
        reason=row["reason"],
        first_seen_at=row["first_seen_at"],
        published_at=row["published_at"],
        evidence=_load(row["evidence_json"], {}),
        created_at=row["created_at"],
    )


def _viral_schedule(row: sqlite3.Row) -> ViralSchedule:
    return ViralSchedule(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        bucket=row["bucket"],
        interval_seconds=row["interval_seconds"],
        graph_type=row["graph_type"],
        active=bool(row["active"]),
        next_run_at=row["next_run_at"],
        last_run_at=row["last_run_at"],
        last_job_id=row["last_job_id"],
        iterations_run=row["iterations_run"],
        metadata=_load(row["metadata_json"], {}),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _score(row: sqlite3.Row) -> Score:
    return Score(
        id=row["id"],
        project_id=row["project_id"],
        target_type=row["target_type"],
        target_id=row["target_id"],
        score_name=row["score_name"],
        score_value=row["score_value"],
        components=_load(row["components_json"], {}),
        explanation=row["explanation"],
        created_at=row["created_at"],
    )


def _report(row: sqlite3.Row) -> Report:
    return Report(
        id=row["id"],
        project_id=row["project_id"],
        report_type=row["report_type"],
        title=row["title"],
        markdown=row["markdown"],
        json_payload=_load(row["json_payload"], {}),
        created_at=row["created_at"],
    )


def _job(row: sqlite3.Row) -> Job:
    return Job(
        id=row["id"],
        project_id=row["project_id"],
        job_type=row["job_type"],
        status=row["status"],
        progress_current=row["progress_current"],
        progress_total=row["progress_total"],
        eta_seconds=row["eta_seconds"],
        message=row["message"],
        resumable=bool(row["resumable"]),
        input=_load(row["input_json"], {}),
        output=_load(row["output_json"], {}),
        error_message=row["error_message"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
    )
