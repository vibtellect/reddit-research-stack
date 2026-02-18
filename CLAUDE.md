# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Reddit market research automation stack that monitors r/selbststaendig (German self-employment subreddit) to identify business opportunities. Data flows through four sequential analysis stages, each a separate Python module.

## Commands

All operations run via Docker Compose. Copy `.env.example` to `.env` before first use.

**Start infrastructure:**
```bash
docker compose up -d postgres hasura hasura-init
```

**Run each analysis stage:**
```bash
docker compose run --rm collector                                         # Scrape Reddit posts/comments
docker compose run --rm --build collector python -m app.topic_analysis   # Classify into 11 topics
docker compose run --rm --build collector python -m app.market_analysis  # Subclusters & market signals
docker compose run --rm --build collector python -m app.priority_scoring # Score & tier opportunities
```

**Run with date range (for topic_analysis):**
```bash
docker compose run --rm --build \
  -e ANALYSIS_START_DATE=2026-01-01 \
  -e ANALYSIS_END_DATE=2026-02-18 \
  collector python -m app.topic_analysis
```

**Inspect the database:**
```bash
docker compose exec postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT COUNT(*) FROM subreddit_posts"
```

**Hasura GraphQL console:** `http://localhost:8080/console` (admin secret from `.env`)

## Architecture

### Analysis Pipeline

```
Reddit API → app.main (scraper) → PostgreSQL
                                      ↓
                           app.topic_analysis (11 topics, regex-based)
                                      ↓
                           app.market_analysis (subclusters, pain/pay/trust signals)
                                      ↓
                           app.priority_scoring (4-tier opportunity ranking)
```

Hasura GraphQL Engine auto-tracks all tables and exposes them as a GraphQL API.

### Python Modules (`collector/app/`)

- **`main.py`** — Scraper. Fetches `/r/subreddit/new.json`, recursively flattens comment trees, upserts to DB. Author anonymization via SHA256 (salted). Handles rate limits with configurable delay.
- **`text_analysis.py`** — NLP helpers: German stopword filtering, keyword extraction (top-N tokens ≥3 chars), extractive text summarization by sentence scoring.
- **`topic_analysis.py`** — Classifies posts into 11 hardcoded German business topics using regex pattern matching on post+comment text. Writes `topic_analysis_runs`, `topic_post_labels`, and rollup tables.
- **`market_analysis.py`** — Assigns 2–3 subclusters per main topic and detects `pain_intensity`, `willingness_to_pay`, `trust_privacy` signals. Produces weekly rollups.
- **`priority_scoring.py`** — Scores topics using: `(demand×0.45) + (pain×0.35) + (monetization×0.20) - (trust_risk×0.15)`. Assigns Tier 1–4.

### Database Schema Layers

SQL migrations in `db/init/` run in order at container startup:
1. `001_schema.sql` — `subreddit_posts`, `post_comments`, `scan_runs`
2. `002_topic_analysis.sql` — `topic_analysis_runs`, `topic_post_labels`, `topic_daily_rollups`, `topic_overview`, `topic_examples`
3. `003_market_analysis.sql` — `topic_subcluster_rollups`, `topic_weekly_rollups`, `topic_signal_rollups`
4. `004_topic_priority.sql` — `topic_priority_scores`

### Key Environment Variables

| Variable | Purpose |
|---|---|
| `SUBREDDIT` | Target subreddit (default: `selbststaendig`) |
| `MAX_POSTS` / `MAX_PAGES` | Scrape limits (capped at 5000 / 200) |
| `START_DATE` / `END_DATE` | Date filter for scraper (YYYY-MM-DD) |
| `REQUEST_DELAY_SECONDS` | Rate limiting delay; increase if getting 429s |
| `ANONYMIZE_AUTHORS` | Hash author names (default: `true`) |
| `ANALYSIS_START_DATE` / `ANALYSIS_END_DATE` | Date range passed at runtime to analysis modules |
