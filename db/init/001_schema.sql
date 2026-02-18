CREATE TABLE IF NOT EXISTS subreddit_posts (
  id BIGSERIAL PRIMARY KEY,
  subreddit TEXT NOT NULL,
  post_id TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  author TEXT,
  author_hash TEXT,
  created_utc TIMESTAMPTZ NOT NULL,
  url TEXT,
  permalink TEXT NOT NULL,
  score INTEGER NOT NULL DEFAULT 0,
  upvote_ratio DOUBLE PRECISION,
  num_comments INTEGER NOT NULL DEFAULT 0,
  is_self BOOLEAN NOT NULL DEFAULT FALSE,
  selftext TEXT,
  selftext_summary TEXT,
  keyword_tags TEXT[] NOT NULL DEFAULT '{}',
  captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS post_comments (
  id BIGSERIAL PRIMARY KEY,
  post_id TEXT NOT NULL REFERENCES subreddit_posts(post_id) ON DELETE CASCADE,
  comment_id TEXT NOT NULL UNIQUE,
  parent_comment_id TEXT,
  author TEXT,
  author_hash TEXT,
  body TEXT NOT NULL,
  score INTEGER NOT NULL DEFAULT 0,
  depth INTEGER NOT NULL DEFAULT 0,
  created_utc TIMESTAMPTZ NOT NULL,
  captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scan_runs (
  id BIGSERIAL PRIMARY KEY,
  subreddit TEXT NOT NULL,
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  finished_at TIMESTAMPTZ,
  status TEXT NOT NULL DEFAULT 'running',
  posts_scanned INTEGER NOT NULL DEFAULT 0,
  comments_scanned INTEGER NOT NULL DEFAULT 0,
  error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_subreddit_posts_subreddit_created
  ON subreddit_posts (subreddit, created_utc DESC);

CREATE INDEX IF NOT EXISTS idx_subreddit_posts_keywords
  ON subreddit_posts USING GIN (keyword_tags);

CREATE INDEX IF NOT EXISTS idx_post_comments_post_created
  ON post_comments (post_id, created_utc DESC);

CREATE INDEX IF NOT EXISTS idx_scan_runs_subreddit_started
  ON scan_runs (subreddit, started_at DESC);

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_update_subreddit_posts ON subreddit_posts;
CREATE TRIGGER trg_update_subreddit_posts
BEFORE UPDATE ON subreddit_posts
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_update_post_comments ON post_comments;
CREATE TRIGGER trg_update_post_comments
BEFORE UPDATE ON post_comments
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
