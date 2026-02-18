from __future__ import annotations

import hashlib
import logging
import os
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg2
import requests
from psycopg2.extras import execute_values

from .text_analysis import extract_keywords, summarize_text


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


REDDIT_BASE_URL = "https://www.reddit.com"
REQUEST_METRICS = {
    "scan_started_monotonic": 0.0,
    "request_count": 0,
    "listing_request_count": 0,
    "comment_request_count": 0,
}


@dataclass
class Config:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    subreddit: str
    max_posts: int
    max_pages: int
    start_utc: datetime | None
    end_utc: datetime | None
    user_agent: str
    request_delay_seconds: float
    anonymize_authors: bool
    author_hash_salt: str


def parse_date_env(value: str | None, *, is_end: bool) -> datetime | None:
    raw = (value or "").strip()
    if not raw:
        return None
    day = datetime.strptime(raw, "%Y-%m-%d").replace(tzinfo=UTC)
    if is_end:
        return day + timedelta(days=1) - timedelta(microseconds=1)
    return day


def load_config() -> Config:
    max_posts_raw = os.getenv("MAX_POSTS") or os.getenv("POSTS_LIMIT", "25")
    return Config(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "reddit_research"),
        db_user=os.getenv("DB_USER", "reddit"),
        db_password=os.getenv("DB_PASSWORD", "reddit"),
        subreddit=os.getenv("SUBREDDIT", "selbststaendig"),
        max_posts=max(1, min(5000, int(max_posts_raw))),
        max_pages=max(1, min(200, int(os.getenv("MAX_PAGES", "50")))),
        start_utc=parse_date_env(os.getenv("START_DATE"), is_end=False),
        end_utc=parse_date_env(os.getenv("END_DATE"), is_end=True),
        user_agent=os.getenv(
            "USER_AGENT",
            "market-research-bot/0.1 (for personal research; contact: replace_me)",
        ),
        request_delay_seconds=max(0.5, float(os.getenv("REQUEST_DELAY_SECONDS", "1.2"))),
        anonymize_authors=os.getenv("ANONYMIZE_AUTHORS", "true").lower() == "true",
        author_hash_salt=os.getenv("AUTHOR_HASH_SALT", "change-me"),
    )


def make_author_fields(author: str | None, anonymize: bool, salt: str) -> tuple[str | None, str | None]:
    normalized = (author or "").strip() or None
    if not normalized:
        return None, None
    if anonymize:
        value = f"{salt}:{normalized}".encode("utf-8")
        return None, hashlib.sha256(value).hexdigest()
    return normalized, None


def utc_from_epoch(epoch: float | int | None) -> datetime:
    if epoch is None:
        return datetime.now(tz=UTC)
    return datetime.fromtimestamp(float(epoch), tz=UTC)


def flatten_comments(children: list[dict[str, Any]], depth: int = 0) -> list[dict[str, Any]]:
    flattened: list[dict[str, Any]] = []
    for child in children:
        if child.get("kind") != "t1":
            continue

        data = child.get("data") or {}
        body = (data.get("body") or "").strip()
        if not body:
            continue

        flattened.append(
            {
                "comment_id": data.get("id"),
                "parent_comment_id": (data.get("parent_id") or "").removeprefix("t1_") or None,
                "author": data.get("author"),
                "body": body,
                "score": int(data.get("score") or 0),
                "depth": depth,
                "created_utc": utc_from_epoch(data.get("created_utc")),
            }
        )

        replies = data.get("replies")
        if isinstance(replies, dict):
            nested_children = ((replies.get("data") or {}).get("children")) or []
            flattened.extend(flatten_comments(nested_children, depth + 1))
    return flattened


def fetch_subreddit_posts(config: Config) -> list[dict[str, Any]]:
    url = f"{REDDIT_BASE_URL}/r/{config.subreddit}/new.json"
    posts: list[dict[str, Any]] = []
    after: str | None = None
    page = 0
    reached_lower_bound = False

    while len(posts) < config.max_posts and page < config.max_pages:
        page += 1
        params: dict[str, Any] = {"limit": min(100, config.max_posts - len(posts))}
        if after:
            params["after"] = after
        response = reddit_get(config, url, params)
        payload = response.json()
        listing = payload.get("data") or {}
        children = listing.get("children") or []
        if not children:
            break

        for child in children:
            if child.get("kind") != "t3":
                continue
            data = child.get("data") or {}
            created_utc = utc_from_epoch(data.get("created_utc"))
            if config.end_utc and created_utc > config.end_utc:
                continue
            if config.start_utc and created_utc < config.start_utc:
                reached_lower_bound = True
                break
            posts.append(data)
            if len(posts) >= config.max_posts:
                break

        if reached_lower_bound:
            break
        after = listing.get("after")
        if not after:
            break
        time.sleep(config.request_delay_seconds)

    logger.info(
        "Fetched %s posts from r/%s (pages=%s, start=%s, end=%s)",
        len(posts),
        config.subreddit,
        page,
        config.start_utc.isoformat() if config.start_utc else "-",
        config.end_utc.isoformat() if config.end_utc else "-",
    )
    return posts


def fetch_post_comments(config: Config, post_id: str) -> list[dict[str, Any]]:
    url = f"{REDDIT_BASE_URL}/r/{config.subreddit}/comments/{post_id}.json"
    params = {"limit": 50, "sort": "top"}
    response = reddit_get(config, url, params)
    payload = response.json()
    if len(payload) < 2:
        return []

    comment_listing = payload[1]
    children = ((comment_listing.get("data") or {}).get("children")) or []
    comments = flatten_comments(children)
    logger.info("Fetched %s comments for post %s", len(comments), post_id)
    return comments


def open_db(config: Config):
    return psycopg2.connect(
        host=config.db_host,
        port=config.db_port,
        dbname=config.db_name,
        user=config.db_user,
        password=config.db_password,
    )


def load_existing_comment_counts(conn, post_ids: list[str]) -> dict[str, int]:
    if not post_ids:
        return {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT post_id, COUNT(*)::int AS comment_count
            FROM post_comments
            WHERE post_id = ANY(%s)
            GROUP BY post_id
            """,
            (post_ids,),
        )
        rows = cur.fetchall()
    return {str(post_id): int(count) for post_id, count in rows}


def reset_request_metrics() -> None:
    REQUEST_METRICS["scan_started_monotonic"] = time.monotonic()
    REQUEST_METRICS["request_count"] = 0
    REQUEST_METRICS["listing_request_count"] = 0
    REQUEST_METRICS["comment_request_count"] = 0


def parse_positive_float(value: str | None) -> float | None:
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        number = float(raw)
    except ValueError:
        return None
    return number if number > 0 else None


def rate_limit_wait_seconds(response: requests.Response | None, fallback: float) -> float:
    if response is None:
        return fallback
    retry_after = parse_positive_float(response.headers.get("retry-after"))
    reset_after = parse_positive_float(response.headers.get("x-ratelimit-reset"))
    candidates = [v for v in [retry_after, reset_after] if v is not None]
    if not candidates:
        return fallback
    wait_seconds = max(candidates)
    return min(max(wait_seconds, fallback), 900.0)


def reddit_get(config: Config, url: str, params: dict[str, Any]) -> requests.Response:
    headers = {"User-Agent": config.user_agent}
    merged = {"raw_json": 1, **params}
    retries = 4
    backoff = config.request_delay_seconds
    endpoint_type = "comments" if "/comments/" in url else "listing"

    for attempt in range(1, retries + 1):
        REQUEST_METRICS["request_count"] += 1
        if endpoint_type == "comments":
            REQUEST_METRICS["comment_request_count"] += 1
        else:
            REQUEST_METRICS["listing_request_count"] += 1

        response = requests.get(url, headers=headers, params=merged, timeout=20)
        if response.status_code < 400:
            return response

        if response.status_code in {429, 500, 502, 503, 504} and attempt < retries:
            default_sleep_seconds = backoff * attempt
            sleep_seconds = default_sleep_seconds
            if response.status_code == 429:
                sleep_seconds = rate_limit_wait_seconds(response, default_sleep_seconds)
            elapsed = time.monotonic() - REQUEST_METRICS["scan_started_monotonic"]
            retry_after = response.headers.get("retry-after")
            remaining = response.headers.get("x-ratelimit-remaining")
            reset_at = response.headers.get("x-ratelimit-reset")
            logger.warning(
                (
                    "Reddit request failed (%s) endpoint=%s req_no=%s comments_req=%s listings_req=%s "
                    "elapsed=%.1fs retry_after=%s x_ratelimit_remaining=%s x_ratelimit_reset=%s "
                    "attempt=%s/%s sleep=%.1fs"
                ),
                response.status_code,
                endpoint_type,
                REQUEST_METRICS["request_count"],
                REQUEST_METRICS["comment_request_count"],
                REQUEST_METRICS["listing_request_count"],
                elapsed,
                retry_after,
                remaining,
                reset_at,
                attempt,
                retries,
                sleep_seconds,
            )
            time.sleep(sleep_seconds)
            continue

        response.raise_for_status()

    raise RuntimeError("Unreachable retry loop")


def create_scan_run(cur, subreddit: str) -> int:
    cur.execute(
        """
        INSERT INTO scan_runs (subreddit, status)
        VALUES (%s, 'running')
        RETURNING id
        """,
        (subreddit,),
    )
    return int(cur.fetchone()[0])


def close_scan_run(cur, run_id: int, status: str, posts_scanned: int, comments_scanned: int, error_message: str | None = None):
    cur.execute(
        """
        UPDATE scan_runs
        SET status = %s,
            posts_scanned = %s,
            comments_scanned = %s,
            finished_at = NOW(),
            error_message = %s
        WHERE id = %s
        """,
        (status, posts_scanned, comments_scanned, error_message, run_id),
    )


def upsert_posts(cur, records: list[tuple[Any, ...]]):
    if not records:
        return
    execute_values(
        cur,
        """
        INSERT INTO subreddit_posts (
          subreddit, post_id, title, author, author_hash, created_utc, url, permalink,
          score, upvote_ratio, num_comments, is_self, selftext, selftext_summary, keyword_tags
        )
        VALUES %s
        ON CONFLICT (post_id) DO UPDATE SET
          subreddit = EXCLUDED.subreddit,
          title = EXCLUDED.title,
          author = EXCLUDED.author,
          author_hash = EXCLUDED.author_hash,
          created_utc = EXCLUDED.created_utc,
          url = EXCLUDED.url,
          permalink = EXCLUDED.permalink,
          score = EXCLUDED.score,
          upvote_ratio = EXCLUDED.upvote_ratio,
          num_comments = EXCLUDED.num_comments,
          is_self = EXCLUDED.is_self,
          selftext = EXCLUDED.selftext,
          selftext_summary = EXCLUDED.selftext_summary,
          keyword_tags = EXCLUDED.keyword_tags,
          updated_at = NOW()
        """,
        records,
    )


def upsert_comments(cur, records: list[tuple[Any, ...]]):
    if not records:
        return
    execute_values(
        cur,
        """
        INSERT INTO post_comments (
          post_id, comment_id, parent_comment_id, author, author_hash, body, score, depth, created_utc
        )
        VALUES %s
        ON CONFLICT (comment_id) DO UPDATE SET
          post_id = EXCLUDED.post_id,
          parent_comment_id = EXCLUDED.parent_comment_id,
          author = EXCLUDED.author,
          author_hash = EXCLUDED.author_hash,
          body = EXCLUDED.body,
          score = EXCLUDED.score,
          depth = EXCLUDED.depth,
          created_utc = EXCLUDED.created_utc,
          updated_at = NOW()
        """,
        records,
    )


def run_once(config: Config) -> None:
    with open_db(config) as conn:
        with conn.cursor() as cur:
            run_id = create_scan_run(cur, config.subreddit)
            conn.commit()

        posts_scanned = 0
        comments_scanned = 0
        try:
            posts = fetch_subreddit_posts(config)
            post_ids = [str(p.get("id")) for p in posts if p.get("id")]
            existing_comment_counts = load_existing_comment_counts(conn, post_ids)
            for post in posts:
                post_id = post.get("id")
                if not post_id:
                    continue

                title = (post.get("title") or "").strip()
                selftext = (post.get("selftext") or "").strip()
                combined_text = f"{title}\n\n{selftext}".strip()
                keywords = extract_keywords(combined_text)
                summary = summarize_text(combined_text)

                author, author_hash = make_author_fields(
                    post.get("author"), config.anonymize_authors, config.author_hash_salt
                )

                post_row = (
                    config.subreddit,
                    post_id,
                    title or "(untitled)",
                    author,
                    author_hash,
                    utc_from_epoch(post.get("created_utc")),
                    post.get("url"),
                    f"{REDDIT_BASE_URL}{post.get('permalink')}",
                    int(post.get("score") or 0),
                    float(post.get("upvote_ratio") or 0.0),
                    int(post.get("num_comments") or 0),
                    bool(post.get("is_self")),
                    selftext,
                    summary,
                    keywords,
                )

                with conn.cursor() as cur:
                    upsert_posts(cur, [post_row])
                conn.commit()
                posts_scanned += 1

                if int(post.get("num_comments") or 0) > 0:
                    expected_max = min(int(post.get("num_comments") or 0), 50)
                    existing_count = existing_comment_counts.get(post_id, 0)
                    if existing_count >= expected_max:
                        continue
                    comment_attempt = 0
                    while comment_attempt < 3:
                        comment_attempt += 1
                        try:
                            comments = fetch_post_comments(config, post_id)
                            comment_rows: list[tuple[Any, ...]] = []
                            for c in comments:
                                c_author, c_author_hash = make_author_fields(
                                    c.get("author"), config.anonymize_authors, config.author_hash_salt
                                )
                                comment_rows.append(
                                    (
                                        post_id,
                                        c["comment_id"],
                                        c["parent_comment_id"],
                                        c_author,
                                        c_author_hash,
                                        c["body"],
                                        c["score"],
                                        c["depth"],
                                        c["created_utc"],
                                    )
                                )
                            if comment_rows:
                                with conn.cursor() as cur:
                                    upsert_comments(cur, comment_rows)
                                conn.commit()
                            comments_scanned += len(comments)
                            existing_comment_counts[post_id] = max(
                                existing_comment_counts.get(post_id, 0), len(comments)
                            )
                            break
                        except requests.HTTPError as exc:
                            status_code = exc.response.status_code if exc.response is not None else "unknown"
                            if status_code == 429 and comment_attempt < 3:
                                wait_seconds = rate_limit_wait_seconds(
                                    exc.response, config.request_delay_seconds * 10
                                )
                                logger.warning(
                                    "HTTP 429 on post %s. Waiting %.1fs before retry %s/3",
                                    post_id,
                                    wait_seconds,
                                    comment_attempt + 1,
                                )
                                time.sleep(wait_seconds)
                                continue
                            logger.warning("Skipping comments for post %s due to HTTP %s", post_id, status_code)
                            time.sleep(config.request_delay_seconds * 5)
                            break
                        except Exception:
                            logger.warning("Skipping comments for post %s due to unexpected error", post_id, exc_info=True)
                            time.sleep(config.request_delay_seconds * 2)
                            break

                if posts_scanned % 100 == 0:
                    logger.info(
                        "Progress: posts_scanned=%s comments_scanned=%s requests=%s",
                        posts_scanned,
                        comments_scanned,
                        REQUEST_METRICS["request_count"],
                    )

                time.sleep(config.request_delay_seconds)

            with conn.cursor() as cur:
                close_scan_run(cur, run_id, "success", posts_scanned, comments_scanned)
                conn.commit()

            logger.info(
                "Completed scan successfully: posts=%s comments=%s",
                posts_scanned,
                comments_scanned,
            )
        except Exception as exc:
            logger.exception("Scan failed")
            with conn.cursor() as cur:
                close_scan_run(
                    cur,
                    run_id,
                    "failed",
                    posts_scanned,
                    comments_scanned,
                    error_message=str(exc)[:1000],
                )
                conn.commit()
            raise


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Reddit research scraper")
    parser.add_argument("--subreddit", help="Override SUBREDDIT env var")
    parser.add_argument("--start-date", dest="start_date", help="Override START_DATE (YYYY-MM-DD)")
    parser.add_argument("--end-date", dest="end_date", help="Override END_DATE (YYYY-MM-DD)")
    parser.add_argument("--max-posts", dest="max_posts", type=int, help="Override MAX_POSTS")
    parser.add_argument("--max-pages", dest="max_pages", type=int, help="Override MAX_PAGES")
    args, _ = parser.parse_known_args()

    config = load_config()
    if args.subreddit:
        config.subreddit = args.subreddit
    if args.start_date:
        config.start_utc = parse_date_env(args.start_date, is_end=False)
    if args.end_date:
        config.end_utc = parse_date_env(args.end_date, is_end=True)
    if args.max_posts is not None:
        config.max_posts = max(1, min(5000, args.max_posts))
    if args.max_pages is not None:
        config.max_pages = max(1, min(200, args.max_pages))

    reset_request_metrics()
    logger.info(
        "Starting scan for r/%s (max_posts=%s max_pages=%s start=%s end=%s anonymize_authors=%s)",
        config.subreddit,
        config.max_posts,
        config.max_pages,
        config.start_utc.isoformat() if config.start_utc else "-",
        config.end_utc.isoformat() if config.end_utc else "-",
        config.anonymize_authors,
    )
    run_once(config)


if __name__ == "__main__":
    main()
