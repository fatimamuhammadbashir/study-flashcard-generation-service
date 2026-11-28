"""Text normalization, sentence splitting and similarity helpers."""

from __future__ import annotations

import re

_ABBREVIATIONS = ("Mr.", "Mrs.", "Ms.", "Dr.", "Prof.", "No.", "e.g.", "i.e.")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")

STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "has",
    "have",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "their",
    "this",
    "to",
    "was",
    "were",
    "which",
    "with",
    "where",
    "when",
}


def normalize_text(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("Text must be a string.")
    text = raw.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_sentences(text: str) -> list[dict]:
    sentences: list[dict] = []
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    for paragraph_index, paragraph in enumerate(paragraphs):
        joined = " ".join(line.strip() for line in paragraph.splitlines() if line.strip())
        protected = joined
        placeholders: dict[str, str] = {}
        for index, abbreviation in enumerate(_ABBREVIATIONS):
            marker = f"__ABBR{index}__"
            placeholders[marker] = abbreviation
            protected = protected.replace(abbreviation, marker)
        for part in _SENTENCE_SPLIT.split(protected):
            for marker, abbreviation in placeholders.items():
                part = part.replace(marker, abbreviation)
            cleaned = re.sub(r"\s+", " ", part).strip()
            if not cleaned:
                continue
            sentences.append(
                {
                    "sentence_id": len(sentences) + 1,
                    "paragraph": paragraph_index + 1,
                    "text": cleaned,
                    "word_count": word_count(cleaned),
                    "is_heading": (
                        len(sentences) == 0
                        and not cleaned.endswith((".", "!", "?"))
                        and word_count(cleaned) <= 14
                    ),
                }
            )
    return sentences


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9£$%]+(?:['’-][A-Za-z0-9]+)*", text))


def normalize_for_match(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def content_tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return [word for word in words if word not in STOPWORDS and len(word) > 1]


def jaccard_similarity(left: str, right: str) -> float:
    left_tokens = set(content_tokens(left))
    right_tokens = set(content_tokens(right))
    if not left_tokens and not right_tokens:
        return 1.0
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def truncate_text(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"
