-- 005_subreddit_management.sql
-- Management table for tracked subreddits, job queue, and keyword trend view

CREATE TABLE IF NOT EXISTS managed_subreddits (
  id               BIGSERIAL PRIMARY KEY,
  name             TEXT UNIQUE NOT NULL,
  language         TEXT NOT NULL DEFAULT 'de' CHECK (language IN ('de', 'en')),
  active           BOOLEAN NOT NULL DEFAULT TRUE,
  taxonomy_version TEXT,
  priority_weight  NUMERIC(5,2) DEFAULT 1.0,
  last_scrape_at   TIMESTAMPTZ,
  last_analysis_at TIMESTAMPTZ,
  created_at       TIMESTAMPTZ DEFAULT NOW()
);

-- Seed the default subreddit
INSERT INTO managed_subreddits (name, language, active)
VALUES ('selbststaendig', 'de', true)
ON CONFLICT (name) DO NOTHING;

-- Job queue for scrape/analysis pipeline runs
CREATE TABLE IF NOT EXISTS pipeline_jobs (
  id           BIGSERIAL PRIMARY KEY,
  job_type     TEXT NOT NULL CHECK (job_type IN ('scrape', 'analyze', 'full_pipeline')),
  subreddit    TEXT NOT NULL,
  params       JSONB NOT NULL DEFAULT '{}'::jsonb,
  status       TEXT NOT NULL DEFAULT 'queued'
                 CHECK (status IN ('queued', 'running', 'success', 'failed', 'cancelled')),
  attempt      INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  started_at   TIMESTAMPTZ,
  finished_at  TIMESTAMPTZ,
  log_excerpt  TEXT,
  created_at   TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pipeline_jobs_status_created
  ON pipeline_jobs (status, created_at)
  WHERE status IN ('queued', 'running');

-- Keyword trend view: includes run_id + subreddit for clean per-run filtering
CREATE OR REPLACE VIEW keyword_topic_weekly AS
SELECT
  tar.subreddit,
  tpl.run_id,
  tpl.topic_key,
  tpl.topic_label,
  DATE_TRUNC('week', sp.created_utc)::DATE AS week_start,
  kw.keyword,
  COUNT(*) AS keyword_count
FROM topic_post_labels tpl
JOIN topic_analysis_runs tar ON tar.id = tpl.run_id
JOIN subreddit_posts sp ON sp.post_id = tpl.post_id
CROSS JOIN LATERAL unnest(sp.keyword_tags) AS kw(keyword)
GROUP BY tar.subreddit, tpl.run_id, tpl.topic_key, tpl.topic_label, week_start, kw.keyword
HAVING COUNT(*) >= 2
ORDER BY week_start DESC, keyword_count DESC;
