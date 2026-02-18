from __future__ import annotations

import re
from collections import Counter


GERMAN_STOPWORDS = {
    "aber", "alle", "allem", "allen", "aller", "alles", "als", "also", "am", "an",
    "ander", "andere", "anderem", "anderen", "anderer", "anderes", "anderm", "andern",
    "anderr", "anders", "auch", "auf", "aus", "bei", "bin", "bis", "bist", "da", "damit",
    "dann", "der", "den", "des", "dem", "die", "das", "dass", "daß", "derselbe",
    "derselben", "denselben", "desselben", "demselben", "dieselbe", "dieselben", "dasselbe",
    "dazu", "dein", "deine", "deinem", "deinen", "deiner", "deines", "denn", "derer",
    "dessen", "dich", "dir", "du", "dies", "diese", "diesem", "diesen", "dieser", "dieses",
    "doch", "dort", "durch", "ein", "eine", "einem", "einen", "einer", "eines", "einig",
    "einige", "einigem", "einigen", "einiger", "einiges", "einmal", "er", "ihn", "ihm", "es",
    "etwas", "euer", "eure", "eurem", "euren", "eurer", "eures", "für", "gegen", "gewesen",
    "hab", "habe", "haben", "hat", "hatte", "hatten", "hier", "hin", "hinter", "ich", "mich",
    "mir", "ihr", "ihre", "ihrem", "ihren", "ihrer", "ihres", "euch", "im", "in", "indem",
    "ins", "ist", "jede", "jedem", "jeden", "jeder", "jedes", "jene", "jenem", "jenen",
    "jener", "jenes", "jetzt", "kann", "kein", "keine", "keinem", "keinen", "keiner",
    "keines", "können", "könnte", "machen", "man", "manche", "manchem", "manchen",
    "mancher", "manches", "mein", "meine", "meinem", "meinen", "meiner", "meines", "mit",
    "muss", "musste", "nach", "nicht", "nichts", "noch", "nun", "nur", "ob", "oder", "ohne",
    "sehr", "sein", "seine", "seinem", "seinen", "seiner", "seines", "selbst", "sich", "sie",
    "ihnen", "sind", "so", "solche", "solchem", "solchen", "solcher", "solches", "soll",
    "sollte", "sondern", "sonst", "über", "um", "und", "uns", "unse", "unsem", "unsen",
    "unser", "unses", "unter", "viel", "vom", "von", "vor", "war", "waren", "warst", "was",
    "weg", "weil", "weiter", "welche", "welchem", "welchen", "welcher", "welches", "wenn",
    "werde", "werden", "wie", "wieder", "will", "wir", "wird", "wirst", "wo", "wollen",
    "wollte", "während", "würde", "würden", "zu", "zum", "zur", "zwar", "zwischen"
}


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_keywords(text: str, top_n: int = 8) -> list[str]:
    cleaned = _normalize_text(text.lower())
    tokens = re.findall(r"[a-zA-ZäöüÄÖÜß][a-zA-ZäöüÄÖÜß0-9_-]{2,}", cleaned)
    tokens = [t for t in tokens if t not in GERMAN_STOPWORDS]
    counts = Counter(tokens)
    return [term for term, _ in counts.most_common(top_n)]


def summarize_text(text: str, max_sentences: int = 3) -> str:
    cleaned = _normalize_text(text)
    if not cleaned:
        return ""

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    full_tokens = re.findall(r"[a-zA-ZäöüÄÖÜß][a-zA-ZäöüÄÖÜß0-9_-]{2,}", cleaned.lower())
    full_tokens = [t for t in full_tokens if t not in GERMAN_STOPWORDS]
    if not full_tokens:
        return " ".join(sentences[:max_sentences])

    freq = Counter(full_tokens)
    scored: list[tuple[float, int, str]] = []
    for idx, sentence in enumerate(sentences):
        words = re.findall(r"[a-zA-ZäöüÄÖÜß][a-zA-ZäöüÄÖÜß0-9_-]{2,}", sentence.lower())
        words = [w for w in words if w not in GERMAN_STOPWORDS]
        if not words:
            continue
        sentence_score = sum(freq[w] for w in words) / len(words)
        scored.append((sentence_score, idx, sentence))

    if not scored:
        return " ".join(sentences[:max_sentences])

    top = sorted(scored, key=lambda x: x[0], reverse=True)[:max_sentences]
    top = sorted(top, key=lambda x: x[1])
    return " ".join(sentence for _, _, sentence in top)
