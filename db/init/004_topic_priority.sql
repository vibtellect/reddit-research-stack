CREATE TABLE IF NOT EXISTS topic_priority_scores (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  demand_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  pain_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  monetization_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  trust_risk_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  opportunity_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  priority_tier TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, topic_key)
);

CREATE INDEX IF NOT EXISTS idx_topic_priority_scores_run
  ON topic_priority_scores (run_id, opportunity_score DESC);
