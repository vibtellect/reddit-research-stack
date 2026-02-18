"""
pipeline runner – polls pipeline_jobs and executes scrape/analyze tasks.
Runs as a long-lived service: docker compose up runner
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import time
from typing import Any

import psycopg2

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)

POLL_INTERVAL = 5  # seconds between polls when queue is empty
MAX_LOG_BYTES = 4000


def open_db():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "reddit_research"),
        user=os.getenv("DB_USER", "reddit"),
        password=os.getenv("DB_PASSWORD", "reddit"),
    )


def claim_job(conn) -> dict[str, Any] | None:
    """Atomically claim the oldest queued job. Returns None if queue is empty."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE pipeline_jobs
            SET status = 'running',
                attempt = attempt + 1,
                started_at = NOW()
            WHERE id = (
                SELECT id FROM pipeline_jobs
                WHERE status = 'queued'
                  AND attempt < max_attempts
                ORDER BY created_at ASC
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id, job_type, subreddit, params
            """
        )
        row = cur.fetchone()
        conn.commit()
    if not row:
        return None
    return {"id": row[0], "job_type": row[1], "subreddit": row[2], "params": row[3] or {}}


def finish_job(conn, job_id: int, status: str, log: str | None) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE pipeline_jobs
            SET status = %s,
                finished_at = NOW(),
                log_excerpt = %s
            WHERE id = %s
            """,
            (status, (log or "")[:MAX_LOG_BYTES] or None, job_id),
        )
        conn.commit()


def update_last_timestamps(conn, subreddit: str, job_type: str) -> None:
    """Keep managed_subreddits timestamps current after successful jobs."""
    if job_type in ("scrape", "full_pipeline"):
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE managed_subreddits SET last_scrape_at = NOW() WHERE name = %s",
                (subreddit,),
            )
            conn.commit()
    if job_type in ("analyze", "full_pipeline"):
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE managed_subreddits SET last_analysis_at = NOW() WHERE name = %s",
                (subreddit,),
            )
            conn.commit()


def build_commands(job: dict[str, Any]) -> list[list[str]]:
    """Return list of command lists to run sequentially for the given job."""
    subreddit = job["subreddit"]
    params = job["params"]
    analysis_steps = [
        ["python", "-m", "app.topic_analysis"],
        ["python", "-m", "app.market_analysis"],
        ["python", "-m", "app.priority_scoring"],
    ]
    scrape_cmd = ["python", "-m", "app.main", "--subreddit", subreddit]
    if params.get("start_date"):
        scrape_cmd += ["--start-date", params["start_date"]]
    if params.get("end_date"):
        scrape_cmd += ["--end-date", params["end_date"]]
    if params.get("max_posts"):
        scrape_cmd += ["--max-posts", str(params["max_posts"])]

    if job["job_type"] == "scrape":
        return [scrape_cmd]
    if job["job_type"] == "analyze":
        return analysis_steps
    # full_pipeline
    return [scrape_cmd] + analysis_steps


def run_job(job: dict[str, Any]) -> tuple[int, str]:
    """Execute the job commands, return (exit_code, combined_log)."""
    env = os.environ.copy()
    env["SUBREDDIT"] = job["subreddit"]

    commands = build_commands(job)
    log_parts: list[str] = []

    for cmd in commands:
        label = " ".join(cmd)
        log_parts.append(f"\n=== {label} ===\n")
        logger.info("Running: %s", label)
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            env=env,
            cwd="/app",
        )
        log_parts.append(result.stdout)
        if result.stderr:
            log_parts.append(result.stderr)
        if result.returncode != 0:
            log_parts.append(f"\n[exited with code {result.returncode}]\n")
            return result.returncode, "".join(log_parts)

    return 0, "".join(log_parts)


def main() -> None:
    logger.info("Pipeline runner started. Polling every %ss.", POLL_INTERVAL)
    while True:
        try:
            with open_db() as conn:
                job = claim_job(conn)
                if job:
                    logger.info(
                        "Claimed job id=%s type=%s subreddit=%s",
                        job["id"], job["job_type"], job["subreddit"],
                    )
                    exitcode, log = run_job(job)
                    status = "success" if exitcode == 0 else "failed"
                    finish_job(conn, job["id"], status, log)
                    if status == "success":
                        update_last_timestamps(conn, job["subreddit"], job["job_type"])
                    logger.info("Job %s finished: %s (exit=%s)", job["id"], status, exitcode)
                else:
                    time.sleep(POLL_INTERVAL)
        except psycopg2.OperationalError as exc:
            logger.warning("DB connection error, retrying in 10s: %s", exc)
            time.sleep(10)
        except Exception:
            logger.exception("Unexpected runner error, continuing in 5s")
            time.sleep(5)


if __name__ == "__main__":
    main()
