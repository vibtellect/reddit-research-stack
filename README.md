# Reddit Market Research Stack (Personal Use)

Dieses Setup scannt `r/selbststaendig`, speichert Posts + Kommentare in Postgres und macht die Daten per Hasura GraphQL abfragbar.

## Was enthalten ist

- `postgres`: Datenbank mit Tabellen für Posts, Kommentare, Scan-Runs
- `hasura`: GraphQL API + Console
- `collector`: Python Worker, der Reddit scannt und Daten upsertet
- `hasura-init`: trackt Tabellen automatisch in Hasura

## Schnellstart

1. Env-Datei anlegen:

```bash
cd /Users/vitalij/projects/bojatschkin_de/reddit-research-stack
cp .env.example .env
```

2. Stack starten:

```bash
docker compose up -d postgres hasura hasura-init
```

3. Einmaligen Scan ausführen:

```bash
docker compose run --rm collector
```

Optional: 2026-Backfill (YTD) setzen, dann scannen:

```bash
sed -i '' 's/^START_DATE=.*/START_DATE=2026-01-01/' .env
sed -i '' 's/^END_DATE=.*/END_DATE=/' .env
sed -i '' 's/^MAX_POSTS=.*/MAX_POSTS=2000/' .env
sed -i '' 's/^REQUEST_DELAY_SECONDS=.*/REQUEST_DELAY_SECONDS=2.0/' .env
docker compose run --rm collector
```

4. GraphQL öffnen:

- URL: `http://localhost:8080/console`
- Admin Secret: aus `.env` (`HASURA_GRAPHQL_ADMIN_SECRET`)

## Themenanalyse (mit Datum, in DB gespeichert)

Analyse ausführen (Beispiel für 2026 YTD):

```bash
docker compose run --rm --build \
  -e ANALYSIS_START_DATE=2026-01-01 \
  -e ANALYSIS_END_DATE=2026-02-18 \
  collector python -m app.topic_analysis
```

Die Analyse schreibt in:

- `topic_analysis_runs` (Run-Metadaten + Zeitraum)
- `topic_post_labels` (pro Post: Hauptthema, Datum, Kommentaranzahl)
- `topic_daily_rollups` (pro Tag/Thema: Posts, Kommentare, Kennzahlen)
- `topic_overview` (Themen-Gesamtübersicht inkl. `first_seen`, `last_seen`, `peak_day`)
- `topic_examples` (Beispiel-Threads pro Thema inkl. Datum)

Markt-Rollups für alle Themen berechnen:

```bash
docker compose run --rm --build collector python -m app.market_analysis
```

Das erzeugt zusätzlich:

- `topic_subcluster_rollups` (Unterthemen pro Topic)
- `topic_weekly_rollups` (Wochenentwicklung pro Topic)
- `topic_signal_rollups` (Marktsignale wie Schmerz, Zahlungsbereitschaft, Risiko)

Opportunity-Priorisierung berechnen:

```bash
docker compose run --rm --build collector python -m app.priority_scoring
```

Ergebnis in:

- `topic_priority_scores` (scorierte Priorität je Topic)

## Beispiel-GraphQL Queries

Top Themen aus neuesten Posts:

```graphql
query LatestPosts {
  subreddit_posts(
    where: {subreddit: {_eq: "selbststaendig"}}
    order_by: {created_utc: desc}
    limit: 20
  ) {
    post_id
    title
    score
    num_comments
    keyword_tags
    selftext_summary
    created_utc
  }
}
```

Kommentare zu einem Post:

```graphql
query CommentsByPost($postId: String!) {
  post_comments(
    where: {post_id: {_eq: $postId}}
    order_by: [{score: desc}, {created_utc: desc}]
    limit: 50
  ) {
    comment_id
    score
    depth
    body
    created_utc
  }
}
```

## Datenschutz / persönlicher Use-Case

- Standardmäßig werden Autoren anonymisiert (`ANONYMIZE_AUTHORS=true`).
- Für persönliche Marktanalyse reichen normalerweise Titel, Text, Score, Keywords und Summary.
- Wenn du Autoren im Klartext brauchst, setze `ANONYMIZE_AUTHORS=false`.

## Relevante Env-Variablen

- `START_DATE`: optional, Format `YYYY-MM-DD` (UTC, inkl. Tag-Beginn)
- `END_DATE`: optional, Format `YYYY-MM-DD` (UTC, inkl. Tag-Ende)
- `MAX_POSTS`: maximal zu sammelnde Posts pro Lauf (Default 500)
- `MAX_PAGES`: maximale API-Seiten pro Lauf (Default 50)
- `REQUEST_DELAY_SECONDS`: Abstand zwischen Comment-Requests (bei 429 erhöhen, z.B. `2.0` bis `3.0`)

## Nützliche Kommandos

Logs:

```bash
docker compose logs -f hasura
docker compose logs -f postgres
```

DB direkt prüfen:

```bash
docker compose exec postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select count(*) from subreddit_posts;"
docker compose exec postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select count(*) from post_comments;"
```
