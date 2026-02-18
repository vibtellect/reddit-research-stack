CREATE TABLE IF NOT EXISTS topic_analysis_runs (
  id BIGSERIAL PRIMARY KEY,
  subreddit TEXT NOT NULL,
  window_start DATE NOT NULL,
  window_end DATE NOT NULL,
  taxonomy_version TEXT NOT NULL,
  total_posts INTEGER NOT NULL DEFAULT 0,
  total_comments INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS topic_post_labels (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  post_id TEXT NOT NULL REFERENCES subreddit_posts(post_id) ON DELETE CASCADE,
  post_date DATE NOT NULL,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  topic_score INTEGER NOT NULL DEFAULT 0,
  secondary_topics TEXT[] NOT NULL DEFAULT '{}',
  comment_count INTEGER NOT NULL DEFAULT 0,
  unique_comment_authors INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, post_id)
);

CREATE TABLE IF NOT EXISTS topic_daily_rollups (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  day DATE NOT NULL,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  posts_count INTEGER NOT NULL DEFAULT 0,
  comments_count INTEGER NOT NULL DEFAULT 0,
  unique_post_authors INTEGER NOT NULL DEFAULT 0,
  unique_comment_authors INTEGER NOT NULL DEFAULT 0,
  avg_post_score NUMERIC(10, 2) NOT NULL DEFAULT 0,
  avg_comments_per_post NUMERIC(10, 2) NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, day, topic_key)
);

CREATE TABLE IF NOT EXISTS topic_overview (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  posts_count INTEGER NOT NULL DEFAULT 0,
  comments_count INTEGER NOT NULL DEFAULT 0,
  share_posts NUMERIC(10, 4) NOT NULL DEFAULT 0,
  share_comments NUMERIC(10, 4) NOT NULL DEFAULT 0,
  first_seen DATE,
  last_seen DATE,
  peak_day DATE,
  peak_day_comments INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (run_id, topic_key)
);

CREATE TABLE IF NOT EXISTS topic_examples (
  id BIGSERIAL PRIMARY KEY,
  run_id BIGINT NOT NULL REFERENCES topic_analysis_runs(id) ON DELETE CASCADE,
  topic_key TEXT NOT NULL,
  topic_label TEXT NOT NULL,
  post_id TEXT NOT NULL REFERENCES subreddit_posts(post_id) ON DELETE CASCADE,
  post_date DATE NOT NULL,
  title TEXT NOT NULL,
  permalink TEXT NOT NULL,
  num_comments INTEGER NOT NULL DEFAULT 0,
  score INTEGER NOT NULL DEFAULT 0,
  sample_comment TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_topic_post_labels_run_topic_date
  ON topic_post_labels (run_id, topic_key, post_date);

CREATE INDEX IF NOT EXISTS idx_topic_daily_rollups_run_day
  ON topic_daily_rollups (run_id, day);

CREATE INDEX IF NOT EXISTS idx_topic_overview_run
  ON topic_overview (run_id);

CREATE INDEX IF NOT EXISTS idx_topic_examples_run_topic
  ON topic_examples (run_id, topic_key);
