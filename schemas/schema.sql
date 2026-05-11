-- FoxBoo Signal MVP schema
-- SQLite-compatible baseline. Postgres migration can be added later.

CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  category TEXT,
  country TEXT,
  target_audience TEXT,
  brand_rules_json TEXT DEFAULT '{}',
  claim_rules_json TEXT DEFAULT '{}',
  scoring_weights_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  type TEXT NOT NULL,
  base_url TEXT,
  auth_mode TEXT DEFAULT 'none',
  enabled INTEGER DEFAULT 1,
  rate_limit_json TEXT DEFAULT '{}',
  compliance_notes TEXT,
  created_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_sources_project_name
  ON sources(project_id, name);

CREATE TABLE IF NOT EXISTS raw_items (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
  external_id TEXT,
  url TEXT,
  raw_text TEXT,
  raw_json TEXT,
  raw_html_path TEXT,
  fetched_at TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'ok',
  error_message TEXT,
  metadata_json TEXT DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_raw_items_project ON raw_items(project_id);
CREATE INDEX IF NOT EXISTS idx_raw_items_url ON raw_items(url);
CREATE UNIQUE INDEX IF NOT EXISTS idx_raw_items_project_source_external
  ON raw_items(project_id, source_id, external_id)
  WHERE external_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_raw_items_project_source_url
  ON raw_items(project_id, source_id, url)
  WHERE url IS NOT NULL;

CREATE TABLE IF NOT EXISTS content_items (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
  raw_item_id TEXT REFERENCES raw_items(id) ON DELETE SET NULL,
  url TEXT,
  canonical_url TEXT,
  title TEXT,
  body_text TEXT NOT NULL,
  platform TEXT,
  content_type TEXT,
  language TEXT,
  country TEXT,
  published_at TEXT,
  collected_at TEXT NOT NULL,
  author_hash TEXT,
  author_public_label TEXT,
  engagement_json TEXT DEFAULT '{}',
  metadata_json TEXT DEFAULT '{}',
  duplicate_group_id TEXT,
  text_hash TEXT
);

CREATE INDEX IF NOT EXISTS idx_content_project ON content_items(project_id);
CREATE INDEX IF NOT EXISTS idx_content_project_type ON content_items(project_id, content_type);
CREATE INDEX IF NOT EXISTS idx_content_duplicate ON content_items(duplicate_group_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_content_items_raw_item
  ON content_items(raw_item_id)
  WHERE raw_item_id IS NOT NULL;
DROP INDEX IF EXISTS idx_content_items_project_source_canonical;
CREATE INDEX IF NOT EXISTS idx_content_items_project_source_canonical
  ON content_items(project_id, source_id, canonical_url)
  WHERE canonical_url IS NOT NULL;

CREATE TABLE IF NOT EXISTS embeddings (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  content_item_id TEXT NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  provider_name TEXT NOT NULL,
  model_name TEXT NOT NULL,
  dimension INTEGER NOT NULL,
  vector_json TEXT NOT NULL,
  text_hash TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(content_item_id, provider_name, model_name)
);

CREATE INDEX IF NOT EXISTS idx_embeddings_project ON embeddings(project_id);

CREATE TABLE IF NOT EXISTS insights (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  insight_type TEXT NOT NULL,
  text TEXT NOT NULL,
  summary TEXT,
  sentiment TEXT,
  confidence REAL DEFAULT 0,
  score REAL DEFAULT 0,
  claim_risk TEXT DEFAULT 'unknown',
  proof_needed TEXT,
  evidence_item_ids_json TEXT NOT NULL DEFAULT '[]',
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_insights_project_type ON insights(project_id, insight_type);

CREATE TABLE IF NOT EXISTS topics (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  label TEXT NOT NULL,
  summary TEXT,
  keywords_json TEXT DEFAULT '[]',
  item_ids_json TEXT DEFAULT '[]',
  sentiment_json TEXT DEFAULT '{}',
  source_distribution_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS graph_nodes (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  node_type TEXT NOT NULL,
  label TEXT NOT NULL,
  normalized_label TEXT NOT NULL,
  metadata_json TEXT DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_graph_nodes_project_type ON graph_nodes(project_id, node_type);

CREATE TABLE IF NOT EXISTS graph_edges (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_node_id TEXT NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
  target_node_id TEXT NOT NULL REFERENCES graph_nodes(id) ON DELETE CASCADE,
  edge_type TEXT NOT NULL,
  weight REAL DEFAULT 1,
  first_seen TEXT,
  last_seen TEXT,
  metadata_json TEXT DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_graph_edges_project_type ON graph_edges(project_id, edge_type);

CREATE TABLE IF NOT EXISTS watchlists (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  watchlist_type TEXT NOT NULL,
  values_json TEXT DEFAULT '[]',
  active INTEGER DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, name)
);

CREATE INDEX IF NOT EXISTS idx_watchlists_project_type ON watchlists(project_id, watchlist_type);

CREATE TABLE IF NOT EXISTS source_snapshots (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_id TEXT REFERENCES sources(id) ON DELETE SET NULL,
  source_name TEXT,
  platform TEXT,
  snapshot_type TEXT NOT NULL,
  window_start TEXT,
  window_end TEXT,
  item_count INTEGER DEFAULT 0,
  cursor TEXT,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_source_snapshots_project ON source_snapshots(project_id, platform);

CREATE TABLE IF NOT EXISTS content_item_features (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  content_item_id TEXT NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  platform TEXT,
  external_id TEXT,
  creator_hash TEXT,
  creator_label TEXT,
  language TEXT,
  country TEXT,
  location_name TEXT,
  location_country TEXT,
  latitude REAL,
  longitude REAL,
  sound_id TEXT,
  sound_name TEXT,
  media_type TEXT,
  format TEXT,
  duration_seconds REAL,
  engagement_score REAL DEFAULT 0,
  published_at TEXT,
  collected_at TEXT,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(content_item_id)
);

CREATE INDEX IF NOT EXISTS idx_content_item_features_project ON content_item_features(project_id);
CREATE INDEX IF NOT EXISTS idx_content_item_features_external ON content_item_features(project_id, platform, external_id);

CREATE TABLE IF NOT EXISTS content_item_entities (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  content_item_id TEXT NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  entity_type TEXT NOT NULL,
  value TEXT NOT NULL,
  normalized_value TEXT NOT NULL,
  source TEXT DEFAULT 'deterministic',
  confidence REAL DEFAULT 1,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(content_item_id, entity_type, normalized_value)
);

CREATE INDEX IF NOT EXISTS idx_content_item_entities_project_type ON content_item_entities(project_id, entity_type);
CREATE INDEX IF NOT EXISTS idx_content_item_entities_value ON content_item_entities(project_id, normalized_value);

CREATE TABLE IF NOT EXISTS item_urls (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  content_item_id TEXT NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  url TEXT NOT NULL,
  canonical_url TEXT,
  domain TEXT,
  url_type TEXT DEFAULT 'evidence',
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(content_item_id, canonical_url, url_type)
);

CREATE INDEX IF NOT EXISTS idx_item_urls_project_domain ON item_urls(project_id, domain);

CREATE TABLE IF NOT EXISTS item_relations (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  source_content_item_id TEXT REFERENCES content_items(id) ON DELETE CASCADE,
  target_content_item_id TEXT REFERENCES content_items(id) ON DELETE SET NULL,
  relation_type TEXT NOT NULL,
  source_external_id TEXT,
  target_external_id TEXT,
  platform TEXT,
  confidence REAL DEFAULT 0.5,
  observed_at TEXT,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_item_relations_project_type ON item_relations(project_id, relation_type);
CREATE INDEX IF NOT EXISTS idx_item_relations_target_external ON item_relations(project_id, platform, target_external_id);

CREATE TABLE IF NOT EXISTS trend_candidates (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  candidate_type TEXT NOT NULL,
  label TEXT NOT NULL,
  normalized_label TEXT NOT NULL,
  evidence_item_ids_json TEXT DEFAULT '[]',
  entity_ids_json TEXT DEFAULT '[]',
  status TEXT DEFAULT 'active',
  first_seen TEXT,
  last_seen TEXT,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, candidate_type, normalized_label)
);

CREATE INDEX IF NOT EXISTS idx_trend_candidates_project_type ON trend_candidates(project_id, candidate_type);

CREATE TABLE IF NOT EXISTS trend_observations (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  candidate_id TEXT NOT NULL REFERENCES trend_candidates(id) ON DELETE CASCADE,
  window_start TEXT NOT NULL,
  window_end TEXT NOT NULL,
  bucket TEXT NOT NULL,
  mention_count INTEGER DEFAULT 0,
  unique_creators INTEGER DEFAULT 0,
  total_engagement REAL DEFAULT 0,
  mention_velocity REAL DEFAULT 0,
  engagement_velocity REAL DEFAULT 0,
  acceleration REAL DEFAULT 0,
  growth_score REAL DEFAULT 0,
  source_spread REAL DEFAULT 0,
  creator_spread REAL DEFAULT 0,
  geo_spread REAL DEFAULT 0,
  novelty_score REAL DEFAULT 0,
  confidence REAL DEFAULT 0,
  components_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(candidate_id, window_start, window_end, bucket)
);

CREATE INDEX IF NOT EXISTS idx_trend_observations_project ON trend_observations(project_id, candidate_id);

CREATE TABLE IF NOT EXISTS origin_candidates (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  candidate_id TEXT NOT NULL REFERENCES trend_candidates(id) ON DELETE CASCADE,
  content_item_id TEXT NOT NULL REFERENCES content_items(id) ON DELETE CASCADE,
  origin_type TEXT NOT NULL,
  origin_rank INTEGER DEFAULT 1,
  confidence REAL DEFAULT 0,
  reason TEXT NOT NULL,
  first_seen_at TEXT,
  published_at TEXT,
  evidence_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(candidate_id, content_item_id, origin_type)
);

CREATE INDEX IF NOT EXISTS idx_origin_candidates_project ON origin_candidates(project_id, candidate_id);

CREATE TABLE IF NOT EXISTS pipeline_checkpoints (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  pipeline_name TEXT NOT NULL,
  stage TEXT NOT NULL,
  status TEXT NOT NULL,
  last_cursor TEXT,
  processed_count INTEGER DEFAULT 0,
  total_count INTEGER DEFAULT 0,
  metadata_json TEXT DEFAULT '{}',
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, pipeline_name, stage)
);

CREATE INDEX IF NOT EXISTS idx_pipeline_checkpoints_project ON pipeline_checkpoints(project_id, pipeline_name);

CREATE TABLE IF NOT EXISTS viral_schedules (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  bucket TEXT DEFAULT 'day',
  interval_seconds INTEGER DEFAULT 86400,
  graph_type TEXT DEFAULT 'gexf',
  active INTEGER DEFAULT 1,
  next_run_at TEXT,
  last_run_at TEXT,
  last_job_id TEXT REFERENCES jobs(id) ON DELETE SET NULL,
  iterations_run INTEGER DEFAULT 0,
  metadata_json TEXT DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(project_id, name)
);

CREATE INDEX IF NOT EXISTS idx_viral_schedules_project ON viral_schedules(project_id, active);

CREATE TABLE IF NOT EXISTS scores (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  target_type TEXT NOT NULL,
  target_id TEXT NOT NULL,
  score_name TEXT NOT NULL,
  score_value REAL NOT NULL,
  components_json TEXT DEFAULT '{}',
  explanation TEXT,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_scores_project_target ON scores(project_id, target_type, target_id);

CREATE TABLE IF NOT EXISTS reports (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  report_type TEXT NOT NULL,
  title TEXT NOT NULL,
  markdown TEXT NOT NULL,
  json_payload TEXT DEFAULT '{}',
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_reports_project_type ON reports(project_id, report_type);

CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
  job_type TEXT NOT NULL,
  status TEXT NOT NULL,
  progress_current INTEGER DEFAULT 0,
  progress_total INTEGER DEFAULT 0,
  eta_seconds REAL,
  message TEXT,
  resumable INTEGER DEFAULT 1,
  input_json TEXT DEFAULT '{}',
  output_json TEXT DEFAULT '{}',
  error_message TEXT,
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_project_status ON jobs(project_id, status);
