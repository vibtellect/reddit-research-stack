from __future__ import annotations

import os
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import psycopg2
from psycopg2.extras import execute_values


TAXONOMY_VERSION = "v1-2026-02-18"

TOPIC_DEFINITIONS: list[dict[str, Any]] = [
    {
        "key": "taxes_accounting",
        "label": "Steuern & Buchhaltung",
        "patterns": [
            r"\bsteuer",
            r"\be[- ]?rechnung",
            r"\bxrechnung",
            r"\bumsatzsteuer",
            r"\bbuchhaltung",
            r"\bbeleg",
            r"\bgo?bd",
            r"\bjahresabschluss",
        ],
    },
    {
        "key": "sales_acquisition",
        "label": "Kundengewinnung & Vertrieb",
        "patterns": [
            r"\bakquise",
            r"\bkund",
            r"\bvertrieb",
            r"\blead",
            r"\bangebot",
            r"\bauftrag",
            r"\bverkauf",
            r"\bpricing",
        ],
    },
    {
        "key": "legal_compliance",
        "label": "Recht, Verträge & Compliance",
        "patterns": [
            r"\bvertrag",
            r"\bhaft",
            r"\bstatusfeststellung",
            r"\bscheinselbst",
            r"\bdrv\b",
            r"\babmahn",
            r"\bdatenschutz",
            r"\bimpressum",
        ],
    },
    {
        "key": "it_freelance_market",
        "label": "IT-/Freelance-Markt",
        "patterns": [
            r"\bit[- ]?markt",
            r"\bfreelanc",
            r"\bentwickler",
            r"\bprojekt",
            r"\btagessatz",
            r"\bagentur",
            r"\bsap\b",
            r"\bshopware",
        ],
    },
    {
        "key": "liquidity_finance",
        "label": "Liquidität, Kosten & Finanzierung",
        "patterns": [
            r"\bliquid",
            r"\bschuld",
            r"\bkosten",
            r"\brate",
            r"\bgewinn",
            r"\bentnahme",
            r"\brente",
            r"\bbrutto",
        ],
    },
    {
        "key": "tools_automation",
        "label": "Tools, Prozesse & Automation",
        "patterns": [
            r"\btool",
            r"\bsoftware",
            r"\bsaas\b",
            r"\bautomatis",
            r"\bworkflow",
            r"\bdashboard",
            r"\bkalender",
            r"\bintegration",
        ],
    },
    {
        "key": "international_payments",
        "label": "Internationales & Zahlungsabwicklung",
        "patterns": [
            r"\bausland",
            r"\binternational",
            r"\bsepa",
            r"\bswift",
            r"\bwise",
            r"\bbank",
            r"\bzahlung",
            r"\bwährung",
        ],
    },
    {
        "key": "team_hr",
        "label": "Team, Hiring & Zusammenarbeit",
        "patterns": [
            r"\bmitarbeiter",
            r"\bco-?founder",
            r"\bpartner",
            r"\bhiring",
            r"\bteam",
            r"\bfreelancer",
            r"\bzusammenarbeit",
            r"\bremote",
        ],
    },
    {
        "key": "funding_support",
        "label": "Förderung, Zuschüsse & Behörden",
        "patterns": [
            r"\bförder",
            r"\bihk\b",
            r"\bkompass",
            r"\bzuschuss",
            r"\bstipend",
            r"\bbeh[öo]rd",
            r"\bantrag",
            r"\bgr[üu]ndung",
        ],
    },
]

OTHER_TOPIC = {"key": "other", "label": "Sonstiges"}

TOPIC_DEFINITIONS_EN: list[dict[str, Any]] = [
    {
        "key": "taxes_accounting",
        "label": "Taxes & Accounting",
        "patterns": [
            r"\btax\w*",
            r"\baccountant",
            r"\bbookkeeping",
            r"\bvat\b",
            r"\bself.?assessment",
            r"\binvoic",
            r"\breceipt",
            r"\bdeduction",
        ],
    },
    {
        "key": "sales_acquisition",
        "label": "Sales & Client Acquisition",
        "patterns": [
            r"\bclient",
            r"\blead",
            r"\bpitch",
            r"\bpricing",
            r"\bproposal",
            r"\bclose\s+deal",
            r"\bsales",
            r"\bconvert",
        ],
    },
    {
        "key": "legal_compliance",
        "label": "Legal, Contracts & Compliance",
        "patterns": [
            r"\bcontract",
            r"\bliabilit",
            r"\bcomplian",
            r"\bgdpr",
            r"\bprivacy",
            r"\bnda\b",
            r"\bip\s+right",
            r"\bterms\s+of\s+service",
        ],
    },
    {
        "key": "it_freelance_market",
        "label": "IT & Freelance Market",
        "patterns": [
            r"\bfreelance",
            r"\bdeveloper",
            r"\bproject\b",
            r"\bdaily.?rate",
            r"\bagency",
            r"\bcontractor",
            r"\bupwork",
            r"\bfiverr",
        ],
    },
    {
        "key": "liquidity_finance",
        "label": "Liquidity, Costs & Finance",
        "patterns": [
            r"\bcash.?flow",
            r"\bdebt",
            r"\bcost",
            r"\bprofit",
            r"\bexpens",
            r"\bbudget",
            r"\bfinance",
            r"\binvest",
        ],
    },
    {
        "key": "tools_automation",
        "label": "Tools, Processes & Automation",
        "patterns": [
            r"\btool",
            r"\bsoftware",
            r"\bsaas\b",
            r"\bautomat",
            r"\bworkflow",
            r"\bdashboard",
            r"\bintegrat",
            r"\bscript",
        ],
    },
    {
        "key": "international_payments",
        "label": "International & Payments",
        "patterns": [
            r"\binternational",
            r"\bpayment",
            r"\bsepa",
            r"\bswift",
            r"\btransfer",
            r"\bcurrenc",
            r"\bstripe",
            r"\bpaypal",
        ],
    },
    {
        "key": "team_hr",
        "label": "Team, Hiring & Collaboration",
        "patterns": [
            r"\bemployee",
            r"\bco.?founder",
            r"\bhiring",
            r"\bteam",
            r"\bremote",
            r"\bpartner",
            r"\bstaff",
            r"\boutsorc",
        ],
    },
    {
        "key": "funding_support",
        "label": "Funding, Grants & Support",
        "patterns": [
            r"\bgrant",
            r"\bfunding",
            r"\bsubsid",
            r"\bstartup\s+support",
            r"\bincubator",
            r"\baccelerator",
            r"\binvestor",
            r"\bventure",
        ],
    },
]


@dataclass
class Config:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    subreddit: str
    window_start: date
    window_end: date


def parse_window_date(value: str, fallback: str) -> date:
    raw = (value or fallback).strip()
    return datetime.strptime(raw, "%Y-%m-%d").date()


def load_config() -> Config:
    start = parse_window_date(os.getenv("ANALYSIS_START_DATE", os.getenv("START_DATE", "2026-01-01")), "2026-01-01")
    end_raw = os.getenv("ANALYSIS_END_DATE", os.getenv("END_DATE", "")).strip()
    end = parse_window_date(end_raw if end_raw else datetime.now(tz=UTC).strftime("%Y-%m-%d"), datetime.now(tz=UTC).strftime("%Y-%m-%d"))
    return Config(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "reddit_research"),
        db_user=os.getenv("DB_USER", "reddit"),
        db_password=os.getenv("DB_PASSWORD", "reddit"),
        subreddit=os.getenv("SUBREDDIT", "selbststaendig"),
        window_start=start,
        window_end=end,
    )


def open_db(config: Config):
    return psycopg2.connect(
        host=config.db_host,
        port=config.db_port,
        dbname=config.db_name,
        user=config.db_user,
        password=config.db_password,
    )


def load_posts(conn, config: Config) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT post_id, title, COALESCE(selftext, '') AS selftext, permalink,
                   created_utc::date AS post_date, created_utc, score, num_comments,
                   author_hash
            FROM subreddit_posts
            WHERE subreddit = %s
              AND created_utc::date >= %s
              AND created_utc::date <= %s
            ORDER BY created_utc ASC
            """,
            (config.subreddit, config.window_start, config.window_end),
        )
        rows = cur.fetchall()

    posts = []
    for row in rows:
        posts.append(
            {
                "post_id": row[0],
                "title": row[1] or "",
                "selftext": row[2] or "",
                "permalink": row[3] or "",
                "post_date": row[4],
                "created_utc": row[5],
                "score": int(row[6] or 0),
                "num_comments": int(row[7] or 0),
                "author_hash": row[8],
            }
        )
    return posts


def load_comments(conn, post_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
    if not post_ids:
        return {}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT post_id, comment_id, body, score, author_hash, created_utc::date AS comment_date
            FROM post_comments
            WHERE post_id = ANY(%s)
            ORDER BY post_id, score DESC, created_utc DESC
            """,
            (post_ids,),
        )
        rows = cur.fetchall()

    comments_by_post: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        comments_by_post[row[0]].append(
            {
                "comment_id": row[1],
                "body": row[2] or "",
                "score": int(row[3] or 0),
                "author_hash": row[4],
                "comment_date": row[5],
            }
        )
    return comments_by_post


def score_topics(text: str, topic_defs: list[dict[str, Any]] | None = None) -> dict[str, int]:
    if topic_defs is None:
        topic_defs = TOPIC_DEFINITIONS
    normalized = text.lower()
    result: dict[str, int] = {}
    for topic in topic_defs:
        score = 0
        for pattern in topic["patterns"]:
            score += len(re.findall(pattern, normalized))
        result[topic["key"]] = score
    return result


def choose_topics(scores: dict[str, int]) -> tuple[str, int, list[str]]:
    sorted_topics = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    top_key, top_score = sorted_topics[0]
    if top_score <= 0:
        return OTHER_TOPIC["key"], 0, []

    secondary: list[str] = []
    threshold = max(2, int(top_score * 0.6))
    for key, score in sorted_topics[1:]:
        if score >= threshold:
            secondary.append(key)
    return top_key, top_score, secondary


def topic_label(topic_key: str, topic_defs: list[dict[str, Any]] | None = None) -> str:
    if topic_defs is None:
        topic_defs = TOPIC_DEFINITIONS
    for topic in topic_defs:
        if topic["key"] == topic_key:
            return topic["label"]
    return OTHER_TOPIC["label"]


def create_run(conn, config: Config, total_posts: int, total_comments: int) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO topic_analysis_runs (
              subreddit, window_start, window_end, taxonomy_version, total_posts, total_comments
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                config.subreddit,
                config.window_start,
                config.window_end,
                TAXONOMY_VERSION,
                total_posts,
                total_comments,
            ),
        )
        run_id = int(cur.fetchone()[0])
    conn.commit()
    return run_id


def analyze(config: Config, language: str = "de") -> dict[str, Any]:
    topic_defs = TOPIC_DEFINITIONS_EN if language == "en" else TOPIC_DEFINITIONS
    with open_db(config) as conn:
        posts = load_posts(conn, config)
        post_ids = [p["post_id"] for p in posts]
        comments_by_post = load_comments(conn, post_ids)
        total_comments = sum(len(items) for items in comments_by_post.values())
        run_id = create_run(conn, config, len(posts), total_comments)

        post_label_rows: list[tuple[Any, ...]] = []
        daily_state: dict[tuple[date, str], dict[str, Any]] = defaultdict(
            lambda: {
                "posts_count": 0,
                "comments_count": 0,
                "post_authors": set(),
                "comment_authors": set(),
                "post_score_sum": 0,
            }
        )
        overview_state: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "posts_count": 0,
                "comments_count": 0,
                "first_seen": None,
                "last_seen": None,
                "comments_per_day": defaultdict(int),
                "examples": [],
            }
        )

        for post in posts:
            comments = comments_by_post.get(post["post_id"], [])
            top_comment_texts = [c["body"] for c in comments[:20]]
            corpus = "\n".join([post["title"], post["selftext"], *top_comment_texts])
            scores = score_topics(corpus, topic_defs)
            primary_key, primary_score, secondary = choose_topics(scores)
            primary_label = topic_label(primary_key, topic_defs)
            secondary_labels = [topic_label(k, topic_defs) for k in secondary]

            comment_authors = {c["author_hash"] for c in comments if c["author_hash"]}
            post_label_rows.append(
                (
                    run_id,
                    post["post_id"],
                    post["post_date"],
                    primary_key,
                    primary_label,
                    primary_score,
                    secondary_labels,
                    len(comments),
                    len(comment_authors),
                )
            )

            day_key = (post["post_date"], primary_key)
            day_state = daily_state[day_key]
            day_state["posts_count"] += 1
            day_state["comments_count"] += len(comments)
            if post["author_hash"]:
                day_state["post_authors"].add(post["author_hash"])
            for c in comments:
                if c["author_hash"]:
                    day_state["comment_authors"].add(c["author_hash"])
            day_state["post_score_sum"] += post["score"]

            topic_state = overview_state[primary_key]
            topic_state["posts_count"] += 1
            topic_state["comments_count"] += len(comments)
            topic_state["comments_per_day"][post["post_date"]] += len(comments)
            if topic_state["first_seen"] is None or post["post_date"] < topic_state["first_seen"]:
                topic_state["first_seen"] = post["post_date"]
            if topic_state["last_seen"] is None or post["post_date"] > topic_state["last_seen"]:
                topic_state["last_seen"] = post["post_date"]

            sample_comment = comments[0]["body"][:280] if comments else None
            topic_state["examples"].append(
                {
                    "post_id": post["post_id"],
                    "post_date": post["post_date"],
                    "title": post["title"],
                    "permalink": post["permalink"],
                    "num_comments": post["num_comments"],
                    "score": post["score"],
                    "sample_comment": sample_comment,
                }
            )

        with conn.cursor() as cur:
            if post_label_rows:
                execute_values(
                    cur,
                    """
                    INSERT INTO topic_post_labels (
                      run_id, post_id, post_date, topic_key, topic_label, topic_score,
                      secondary_topics, comment_count, unique_comment_authors
                    )
                    VALUES %s
                    """,
                    post_label_rows,
                )

            daily_rows: list[tuple[Any, ...]] = []
            for (day, key), state in daily_state.items():
                posts_count = state["posts_count"]
                avg_post_score = round(state["post_score_sum"] / posts_count, 2) if posts_count else 0.0
                avg_comments_per_post = round(state["comments_count"] / posts_count, 2) if posts_count else 0.0
                daily_rows.append(
                    (
                        run_id,
                        day,
                        key,
                        topic_label(key, topic_defs),
                        posts_count,
                        state["comments_count"],
                        len(state["post_authors"]),
                        len(state["comment_authors"]),
                        avg_post_score,
                        avg_comments_per_post,
                    )
                )
            if daily_rows:
                execute_values(
                    cur,
                    """
                    INSERT INTO topic_daily_rollups (
                      run_id, day, topic_key, topic_label, posts_count, comments_count,
                      unique_post_authors, unique_comment_authors, avg_post_score, avg_comments_per_post
                    )
                    VALUES %s
                    """,
                    daily_rows,
                )

            overview_rows: list[tuple[Any, ...]] = []
            example_rows: list[tuple[Any, ...]] = []
            total_posts = len(posts) if posts else 1
            total_comments_safe = total_comments if total_comments > 0 else 1
            for key, state in overview_state.items():
                comments_per_day = state["comments_per_day"]
                peak_day = None
                peak_comments = 0
                if comments_per_day:
                    peak_day, peak_comments = max(comments_per_day.items(), key=lambda x: x[1])
                overview_rows.append(
                    (
                        run_id,
                        key,
                        topic_label(key, topic_defs),
                        state["posts_count"],
                        state["comments_count"],
                        round(state["posts_count"] / total_posts, 4),
                        round(state["comments_count"] / total_comments_safe, 4),
                        state["first_seen"],
                        state["last_seen"],
                        peak_day,
                        peak_comments,
                    )
                )

                sorted_examples = sorted(
                    state["examples"],
                    key=lambda x: (x["num_comments"], x["score"]),
                    reverse=True,
                )[:3]
                for ex in sorted_examples:
                    example_rows.append(
                        (
                            run_id,
                            key,
                            topic_label(key, topic_defs),
                            ex["post_id"],
                            ex["post_date"],
                            ex["title"] or "(untitled)",
                            ex["permalink"] or "",
                            int(ex["num_comments"] or 0),
                            int(ex["score"] or 0),
                            ex["sample_comment"],
                        )
                    )

            if overview_rows:
                execute_values(
                    cur,
                    """
                    INSERT INTO topic_overview (
                      run_id, topic_key, topic_label, posts_count, comments_count,
                      share_posts, share_comments, first_seen, last_seen, peak_day, peak_day_comments
                    )
                    VALUES %s
                    """,
                    overview_rows,
                )
            if example_rows:
                execute_values(
                    cur,
                    """
                    INSERT INTO topic_examples (
                      run_id, topic_key, topic_label, post_id, post_date, title,
                      permalink, num_comments, score, sample_comment
                    )
                    VALUES %s
                    """,
                    example_rows,
                )
        conn.commit()

    return {
        "run_id": run_id,
        "posts": len(posts),
        "comments": total_comments,
        "window_start": str(config.window_start),
        "window_end": str(config.window_end),
    }


def main() -> None:
    config = load_config()
    result = analyze(config)
    print(
        "topic-analysis complete",
        f"run_id={result['run_id']}",
        f"posts={result['posts']}",
        f"comments={result['comments']}",
        f"window={result['window_start']}..{result['window_end']}",
    )


if __name__ == "__main__":
    main()
