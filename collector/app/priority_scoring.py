from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

import psycopg2
from psycopg2.extras import execute_values


@dataclass
class Config:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    run_id: int | None


def load_config() -> Config:
    run_id_raw = os.getenv("ANALYSIS_RUN_ID", "").strip()
    run_id = int(run_id_raw) if run_id_raw else None
    return Config(
        db_host=os.getenv("DB_HOST", "localhost"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "reddit_research"),
        db_user=os.getenv("DB_USER", "reddit"),
        db_password=os.getenv("DB_PASSWORD", "reddit"),
        run_id=run_id,
    )


def open_db(config: Config):
    return psycopg2.connect(
        host=config.db_host,
        port=config.db_port,
        dbname=config.db_name,
        user=config.db_user,
        password=config.db_password,
    )


def resolve_run_id(conn, explicit_run_id: int | None) -> int:
    if explicit_run_id is not None:
        return explicit_run_id
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM topic_analysis_runs ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
    if not row:
        raise RuntimeError("No topic_analysis_runs found. Run topic_analysis first.")
    return int(row[0])


def normalize(value: float, max_value: float) -> float:
    if max_value <= 0:
        return 0.0
    return round((value / max_value) * 100.0, 2)


def calc_priority(conn, run_id: int) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT topic_key, topic_label, comments_count
            FROM topic_overview
            WHERE run_id = %s
            """,
            (run_id,),
        )
        overview_rows = cur.fetchall()

        cur.execute(
            """
            SELECT topic_key, signal_key, signal_score
            FROM topic_signal_rollups
            WHERE run_id = %s
            """,
            (run_id,),
        )
        signal_rows = cur.fetchall()

    topics = {
        row[0]: {
            "topic_label": row[1],
            "comments_count": float(row[2] or 0),
            "pain_signal": 0.0,
            "pay_signal": 0.0,
            "trust_signal": 0.0,
        }
        for row in overview_rows
    }
    for topic_key, signal_key, signal_score in signal_rows:
        if topic_key not in topics:
            continue
        score = float(signal_score or 0)
        if signal_key == "pain_intensity":
            topics[topic_key]["pain_signal"] = score
        elif signal_key == "willingness_to_pay":
            topics[topic_key]["pay_signal"] = score
        elif signal_key == "trust_privacy":
            topics[topic_key]["trust_signal"] = score

    max_comments = max((v["comments_count"] for v in topics.values()), default=0.0)
    max_pain = max((v["pain_signal"] for v in topics.values()), default=0.0)
    max_pay = max((v["pay_signal"] for v in topics.values()), default=0.0)
    max_trust = max((v["trust_signal"] for v in topics.values()), default=0.0)

    rows = []
    for topic_key, info in topics.items():
        demand = normalize(info["comments_count"], max_comments)
        pain = normalize(info["pain_signal"], max_pain)
        monetization = normalize(info["pay_signal"], max_pay)
        trust_risk = normalize(info["trust_signal"], max_trust)

        raw_score = (demand * 0.45) + (pain * 0.35) + (monetization * 0.20) - (trust_risk * 0.15)
        opportunity = round(max(raw_score, 0.0), 2)
        if opportunity >= 70:
            tier = "Tier 1"
        elif opportunity >= 50:
            tier = "Tier 2"
        elif opportunity >= 30:
            tier = "Tier 3"
        else:
            tier = "Tier 4"

        rows.append(
            (
                run_id,
                topic_key,
                info["topic_label"],
                demand,
                pain,
                monetization,
                trust_risk,
                opportunity,
                tier,
            )
        )

    with conn.cursor() as cur:
        cur.execute("DELETE FROM topic_priority_scores WHERE run_id = %s", (run_id,))
        if rows:
            execute_values(
                cur,
                """
                INSERT INTO topic_priority_scores (
                  run_id, topic_key, topic_label, demand_score, pain_score,
                  monetization_score, trust_risk_score, opportunity_score, priority_tier
                )
                VALUES %s
                """,
                rows,
            )
    conn.commit()

    return {"run_id": run_id, "topics_scored": len(rows)}


def main() -> None:
    config = load_config()
    with open_db(config) as conn:
        run_id = resolve_run_id(conn, config.run_id)
        result = calc_priority(conn, run_id)
    print(
        "priority-scoring complete",
        f"run_id={result['run_id']}",
        f"topics_scored={result['topics_scored']}",
    )


if __name__ == "__main__":
    main()
