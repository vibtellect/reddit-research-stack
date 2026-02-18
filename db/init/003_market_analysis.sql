CREATE TABLE IF NOT EXISTS topic_subcluster_rollups (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  subcluster_key TEXT NOT NULL,
  subcluster_label TEXT NOT NULL,
  posts_count INTEGER NOT NULL DEFAULT 0,
  comments_count INTEGER NOT NULL DEFAULT 0,
  share_posts_in_topic NUMERIC(10, 4) NOT NULL DEFAULT 0,
  share_comments_in_topic NUMERIC(10, 4) NOT NULL DEFAULT 0,
  first_seen DATE,
  last_seen DATE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, topic_key, subcluster_key)
);

CREATE TABLE IF NOT EXISTS topic_weekly_rollups (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  week_start DATE NOT NULL,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  posts_count INTEGER NOT NULL DEFAULT 0,
  comments_count INTEGER NOT NULL DEFAULT 0,
  avg_comments_per_post NUMERIC(10, 2) NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, week_start, topic_key)
);

CREATE TABLE IF NOT EXISTS topic_signal_rollups (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  signal_key TEXT NOT NULL,
  signal_label TEXT NOT NULL,
  matched_posts INTEGER NOT NULL DEFAULT 0,
  matched_comments INTEGER NOT NULL DEFAULT 0,
  signal_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, topic_key, signal_key)
);

CREATE INDEX IF NOT EXISTS idx_topic_subcluster_rollups_run_topic
  ON topic_subcluster_rollups (run_id, topic_key);

CREATE INDEX IF NOT EXISTS idx_topic_weekly_rollups_run_week
  ON topic_weekly_rollups (run_id, week_start);

CREATE INDEX IF NOT EXISTS idx_topic_signal_rollups_run_topic
  ON topic_signal_rollups (run_id, topic_key);
