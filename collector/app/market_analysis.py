from __future__ import annotations

import os
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import psycopg2
from psycopg2.extras import execute_values


SUBCLUSTER_RULES: dict[str, list[dict[str, Any]]] = {
    "sales_acquisition": [
        {
            "key": "pricing_offer_closing",
            "label": "Pricing, Angebot & Abschluss",
            "patterns": [r"\bpreis", r"\bangebot", r"\bverkauf", r"\babschluss", r"\bconversion"],
        },
        {
            "key": "customer_dependency_conflict",
            "label": "Kundenabhängigkeit & Konflikte",
            "patterns": [r"\bgr[öo][ßs]ter kunde", r"\babh[äa]ngig", r"\bk[üu]ndig", r"\bkonflikt"],
        },
        {
            "key": "lead_gen_acquisition",
            "label": "Akquise & Leadgenerierung",
            "patterns": [r"\bakquise", r"\blead", r"\bkundengewinn", r"\bvertrieb"],
        },
    ],
    "taxes_accounting": [
        {
            "key": "tax_burden_logic",
            "label": "Steuerlast & Steuerlogik",
            "patterns": [r"\bsteuer", r"\bumsatzsteuer", r"\beinkommensteuer", r"\bvorsteuer"],
        },
        {
            "key": "tax_advisor_collab",
            "label": "Steuerberater-Suche & Zusammenarbeit",
            "patterns": [r"\bsteuerberater", r"\bsteuerkanzlei", r"\bberatung"],
        },
        {
            "key": "e_invoicing_processes",
            "label": "E-Rechnung & digitale Rechnungsprozesse",
            "patterns": [r"\be[- ]?rechnung", r"\bxrechnung", r"\bzugferd", r"\bgobd"],
        },
        {
            "key": "accounting_tools",
            "label": "Buchhaltungssoftware & Tool-Auswahl",
            "patterns": [r"\bsevdesk", r"\blexoffice", r"\bdatev", r"\bbuchhaltung", r"\btool"],
        },
    ],
    "liquidity_finance": [
        {
            "key": "cashflow_shortage",
            "label": "Cashflow-Engpässe",
            "patterns": [r"\bliquid", r"\bengpass", r"\bknapp", r"\bzahlungsausfall"],
        },
        {
            "key": "debt_arrears",
            "label": "Schulden & Nachzahlungen",
            "patterns": [r"\bschuld", r"\bnachzahlung", r"\bverbindlichkeit", r"\binsolvenz"],
        },
        {
            "key": "cost_structure",
            "label": "Kostenstruktur & Rücklagen",
            "patterns": [r"\bkosten", r"\br[üu]cklage", r"\bausgaben", r"\bgewinn"],
        },
    ],
    "it_freelance_market": [
        {
            "key": "demand_decline",
            "label": "Nachfragerückgang & Projektflaute",
            "patterns": [r"\blahm", r"\bmarkt.*tot", r"\bwenig projekte", r"\bkeine anfragen"],
        },
        {
            "key": "rate_pressure",
            "label": "Tagessatz- und Preisdruck",
            "patterns": [r"\btagessatz", r"\bstundensatz", r"\bpreisdruck", r"\bunter wert"],
        },
        {
            "key": "platform_agency",
            "label": "Vermittler, Agenturen & Projektzugang",
            "patterns": [r"\bagentur", r"\bvermittler", r"\bplattform", r"\bfreelancer"],
        },
    ],
    "tools_automation": [
        {
            "key": "tool_selection",
            "label": "Tool-Auswahl & Stack-Entscheidung",
            "patterns": [r"\btool", r"\bsoftware", r"\bstack", r"\bdashboard"],
        },
        {
            "key": "automation_workflows",
            "label": "Automatisierung & Prozess-Workflows",
            "patterns": [r"\bautomatis", r"\bworkflow", r"\bintegration", r"\bprozess"],
        },
        {
            "key": "ai_trust_privacy",
            "label": "KI-Vertrauen & Datenschutz",
            "patterns": [r"\bki\b", r"\bopenai", r"\bdatenschutz", r"\bvertrau"],
        },
    ],
    "legal_compliance": [
        {
            "key": "contract_disputes",
            "label": "Vertragskonflikte & Klauseln",
            "patterns": [r"\bvertrag", r"\bklausel", r"\baufzwing", r"\bstreit"],
        },
        {
            "key": "employment_status_risk",
            "label": "Scheinselbstständigkeit & DRV-Risiko",
            "patterns": [r"\bscheinselbst", r"\bstatusfeststellung", r"\bdrv\b", r"\ban[üu]"],
        },
        {
            "key": "liability_compliance",
            "label": "Haftung, Prüfung & Compliance",
            "patterns": [r"\bhaft", r"\bpr[üu]fung", r"\babmahn", r"\bcompliance"],
        },
    ],
    "international_payments": [
        {
            "key": "sepa_swift_bank",
            "label": "SEPA/SWIFT & Bankprobleme",
            "patterns": [r"\bsepa", r"\bswift", r"\bbank", r"\b[üu]berweisung"],
        },
        {
            "key": "payment_providers",
            "label": "Zahlungsanbieter (Wise/PayPal/etc.)",
            "patterns": [r"\bwise", r"\bpaypal", r"\bsumup", r"\bmypos", r"\bhobex"],
        },
        {
            "key": "fx_fees",
            "label": "Währungs- & Gebührenfragen",
            "patterns": [r"\bw[äa]hrung", r"\bgeb[üu]hr", r"\bwechselkurs", r"\bfee"],
        },
    ],
    "funding_support": [
        {
            "key": "ihk_hwk_pressure",
            "label": "IHK/HWK Druck & Frust",
            "patterns": [r"\bihk\b", r"\bhwk\b", r"\bpflicht", r"\bbeitrag"],
        },
        {
            "key": "grants_subsidies",
            "label": "Förderungen & Zuschüsse",
            "patterns": [r"\bf[öo]rder", r"\bzuschuss", r"\bkompass", r"\bstipend"],
        },
        {
            "key": "applications_bureaucracy",
            "label": "Anträge & Behördenprozesse",
            "patterns": [r"\bantrag", r"\bbeh[öo]rd", r"\bgenehmigung", r"\bformular"],
        },
    ],
    "team_hr": [
        {
            "key": "hiring_staffing",
            "label": "Hiring & Staffing",
            "patterns": [r"\bmitarbeiter", r"\bhiring", r"\brecruit", r"\bteam"],
        },
        {
            "key": "cofounder_partner",
            "label": "Co-Founder & Partnerkonflikte",
            "patterns": [r"\bco-?founder", r"\bpartner", r"\brolle", r"\bkonflikt"],
        },
        {
            "key": "productivity_trust",
            "label": "Produktivität, Kontrolle & Vertrauen",
            "patterns": [r"\barbeitszeiterfassung", r"\bvertrau", r"\b[üu]berstunden", r"\bkontroll"],
        },
    ],
}

SIGNAL_RULES = [
    {
        "key": "pain_intensity",
        "label": "Schmerzintensität",
        "patterns": [r"\bproblem", r"\bhilfe", r"\bkrise", r"\bfrust", r"\bverzweifel"],
    },
    {
        "key": "willingness_to_pay",
        "label": "Zahlungsbereitschaft",
        "patterns": [r"\bpreis", r"\bkosten", r"\babo", r"\b[wW][üu]rde .* zahlen", r"\bbudget"],
    },
    {
        "key": "switching_intent",
        "label": "Wechselabsicht",
        "patterns": [r"\bwechsel", r"\balternative", r"\bersatz", r"\bstatt", r"\bumsteigen"],
    },
    {
        "key": "urgency_deadline",
        "label": "Dringlichkeit & Fristen",
        "patterns": [r"\bdringend", r"\bsofort", r"\bfrist", r"\bdeadline", r"\bheute"],
    },
    {
        "key": "compliance_risk",
        "label": "Compliance-/Haftungsrisiko",
        "patterns": [r"\bhaft", r"\bpr[üu]fung", r"\babmahn", r"\bbescheid", r"\bstrafe"],
    },
    {
        "key": "trust_privacy",
        "label": "Vertrauen & Datenschutz",
        "patterns": [r"\bdatenschutz", r"\bki\b", r"\bopenai", r"\bvertrau", r"\bsicher"],
    },
]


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


def compile_patterns(patterns: list[str]) -> list[re.Pattern[str]]:
    return [re.compile(p, flags=re.IGNORECASE) for p in patterns]


def score_patterns(text: str, compiled: list[re.Pattern[str]]) -> int:
    return sum(len(p.findall(text)) for p in compiled)


def choose_subcluster(topic_key: str, text: str) -> tuple[str, str]:
    rules = SUBCLUSTER_RULES.get(topic_key, [])
    if not rules:
        return ("misc", "Gemischt/Unklar")

    best_key = "misc"
    best_label = "Gemischt/Unklar"
    best_score = 0
    for rule in rules:
        compiled = compile_patterns(rule["patterns"])
        score = score_patterns(text, compiled)
        if score > best_score:
            best_score = score
            best_key = rule["key"]
            best_label = rule["label"]
    return (best_key, best_label)


def run_market_analysis(conn, run_id: int) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT l.topic_key, l.topic_label, l.post_id, l.post_date,
                   p.title, COALESCE(p.selftext, '') AS selftext, p.num_comments
            FROM topic_post_labels l
            JOIN subreddit_posts p ON p.post_id = l.post_id
            WHERE l.run_id = %s
            """,
            (run_id,),
        )
        post_rows = cur.fetchall()

        cur.execute(
            """
            SELECT l.topic_key, c.post_id, COALESCE(c.body, '') AS body
            FROM topic_post_labels l
            JOIN post_comments c ON c.post_id = l.post_id
            WHERE l.run_id = %s
            """,
            (run_id,),
        )
        comment_rows = cur.fetchall()

        cur.execute(
            """
            SELECT topic_key, topic_label, posts_count, comments_count
            FROM topic_overview
            WHERE run_id = %s
            """,
            (run_id,),
        )
        overview = {
            row[0]: {
                "topic_label": row[1],
                "posts_count": int(row[2]),
                "comments_count": int(row[3]),
            }
            for row in cur.fetchall()
        }

    comments_by_post: dict[str, list[str]] = defaultdict(list)
    comments_by_topic: dict[str, list[str]] = defaultdict(list)
    for topic_key, post_id, body in comment_rows:
        comments_by_post[post_id].append(body)
        comments_by_topic[topic_key].append(body)

    subcluster_state: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {
            "topic_label": "",
            "subcluster_label": "",
            "posts_count": 0,
            "comments_count": 0,
            "first_seen": None,
            "last_seen": None,
        }
    )
    weekly_state: dict[tuple[date, str], dict[str, Any]] = defaultdict(
        lambda: {"topic_label": "", "posts_count": 0, "comments_count": 0}
    )
    topic_post_texts: dict[str, list[str]] = defaultdict(list)

    for row in post_rows:
        topic_key = row[0]
        topic_label = row[1]
        post_id = row[2]
        post_date = row[3]
        title = row[4] or ""
        selftext = row[5] or ""
        num_comments = len(comments_by_post.get(post_id, []))
        comment_text = "\n".join(comments_by_post.get(post_id, [])[:20])
        corpus = f"{title}\n{selftext}\n{comment_text}"
        subcluster_key, subcluster_label = choose_subcluster(topic_key, corpus)

        key = (topic_key, subcluster_key)
        state = subcluster_state[key]
        state["topic_label"] = topic_label
        state["subcluster_label"] = subcluster_label
        state["posts_count"] += 1
        state["comments_count"] += num_comments
        if state["first_seen"] is None or post_date < state["first_seen"]:
            state["first_seen"] = post_date
        if state["last_seen"] is None or post_date > state["last_seen"]:
            state["last_seen"] = post_date

        # Monday-based week bucket.
        week_start = post_date.fromordinal(post_date.toordinal() - post_date.weekday())
        wkey = (week_start, topic_key)
        wstate = weekly_state[wkey]
        wstate["topic_label"] = topic_label
        wstate["posts_count"] += 1
        wstate["comments_count"] += num_comments

        topic_post_texts[topic_key].append(f"{title}\n{selftext}")

    signal_state: dict[tuple[str, str], dict[str, Any]] = {}
    for topic_key, info in overview.items():
        topic_label = info["topic_label"]
        post_text = "\n".join(topic_post_texts.get(topic_key, []))
        comment_text = "\n".join(comments_by_topic.get(topic_key, []))
        for signal in SIGNAL_RULES:
            compiled = compile_patterns(signal["patterns"])
            matched_posts = score_patterns(post_text, compiled)
            matched_comments = score_patterns(comment_text, compiled)
            score = round(matched_posts + (matched_comments * 0.25), 2)
            signal_state[(topic_key, signal["key"])] = {
                "topic_label": topic_label,
                "signal_label": signal["label"],
                "matched_posts": matched_posts,
                "matched_comments": matched_comments,
                "signal_score": score,
            }

    with conn.cursor() as cur:
        cur.execute("DELETE FROM topic_subcluster_rollups WHERE run_id = %s", (run_id,))
        cur.execute("DELETE FROM topic_weekly_rollups WHERE run_id = %s", (run_id,))
        cur.execute("DELETE FROM topic_signal_rollups WHERE run_id = %s", (run_id,))

        subcluster_rows = []
        for (topic_key, subcluster_key), state in subcluster_state.items():
            topic_counts = overview.get(topic_key, {"posts_count": 1, "comments_count": 1})
            share_posts = round(state["posts_count"] / max(topic_counts["posts_count"], 1), 4)
            share_comments = round(state["comments_count"] / max(topic_counts["comments_count"], 1), 4)
            subcluster_rows.append(
                (
                    run_id,
                    topic_key,
                    state["topic_label"],
                    subcluster_key,
                    state["subcluster_label"],
                    state["posts_count"],
                    state["comments_count"],
                    share_posts,
                    share_comments,
                    state["first_seen"],
                    state["last_seen"],
                )
            )
        if subcluster_rows:
            execute_values(
                cur,
                """
                INSERT INTO topic_subcluster_rollups (
                  run_id, topic_key, topic_label, subcluster_key, subcluster_label,
                  posts_count, comments_count, share_posts_in_topic, share_comments_in_topic,
                  first_seen, last_seen
                )
                VALUES %s
                """,
                subcluster_rows,
            )

        weekly_rows = []
        for (week_start, topic_key), state in weekly_state.items():
            posts_count = state["posts_count"]
            avg_comments_per_post = round(state["comments_count"] / posts_count, 2) if posts_count else 0.0
            weekly_rows.append(
                (
                    run_id,
                    week_start,
                    topic_key,
                    state["topic_label"],
                    posts_count,
                    state["comments_count"],
                    avg_comments_per_post,
                )
            )
        if weekly_rows:
            execute_values(
                cur,
                """
                INSERT INTO topic_weekly_rollups (
                  run_id, week_start, topic_key, topic_label, posts_count,
                  comments_count, avg_comments_per_post
                )
                VALUES %s
                """,
                weekly_rows,
            )

        signal_rows = []
        for (topic_key, signal_key), state in signal_state.items():
            signal_rows.append(
                (
                    run_id,
                    topic_key,
                    state["topic_label"],
                    signal_key,
                    state["signal_label"],
                    state["matched_posts"],
                    state["matched_comments"],
                    state["signal_score"],
                )
            )
        if signal_rows:
            execute_values(
                cur,
                """
                INSERT INTO topic_signal_rollups (
                  run_id, topic_key, topic_label, signal_key, signal_label,
                  matched_posts, matched_comments, signal_score
                )
                VALUES %s
                """,
                signal_rows,
            )
    conn.commit()

    return {
        "run_id": run_id,
        "subclusters": len(subcluster_state),
        "weekly_points": len(weekly_state),
        "signals": len(signal_state),
    }


def main() -> None:
    config = load_config()
    with open_db(config) as conn:
        run_id = resolve_run_id(conn, config.run_id)
        result = run_market_analysis(conn, run_id)
    print(
        "market-analysis complete",
        f"run_id={result['run_id']}",
        f"subclusters={result['subclusters']}",
        f"weekly_points={result['weekly_points']}",
        f"signals={result['signals']}",
    )


if __name__ == "__main__":
    main()
