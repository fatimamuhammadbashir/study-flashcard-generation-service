"""Grounding validation and rejection filter for flashcard candidates."""

from __future__ import annotations

import re

from .lesson_input import find_page
from .text_processing import normalize_for_match

PRONOUN_TERMS = {"it", "this", "that", "these", "those", "there", "they", "he", "she"}
GENERIC_ANSWERS = {"it", "this", "that", "they", "yes", "no", "things", "stuff"}


def contains_phrase(haystack: str, needle: str) -> bool:
    """Return True when needle appears as a whole phrase inside haystack."""
    if not haystack or not needle:
        return False
    pattern = rf"(?<![a-z0-9]){re.escape(needle)}(?![a-z0-9])"
    return re.search(pattern, haystack) is not None


def validate_candidate(candidate: dict, lesson: dict, config: dict) -> dict:
    reasons: list[str] = []
    checks: list[dict] = []

    def add(check_id: str, passed: bool, detail: str) -> None:
        checks.append({"id": check_id, "passed": bool(passed), "detail": detail})
        if not passed:
            reasons.append(detail)

    question = candidate.get("question")
    answer = candidate.get("answer")
    page_number = candidate.get("page")
    excerpt = candidate.get("source_excerpt")

    add(
        "question_present",
        isinstance(question, str) and bool(question.strip()),
        "Question is missing." if not question else "Question is present.",
    )
    add(
        "answer_present",
        isinstance(answer, str) and bool(answer.strip()),
        "Answer is missing." if not answer else "Answer is present.",
    )

    if not isinstance(question, str) or not isinstance(answer, str):
        return {
            "grounded": False,
            "checks": checks,
            "reasons": reasons,
        }

    answer_norm = normalize_for_match(answer)
    full_norm = normalize_for_match(lesson.get("full_text", ""))
    page = (
        find_page(lesson, page_number)
        if isinstance(page_number, int) and not isinstance(page_number, bool)
        else None
    )
    page_norm = normalize_for_match(page["text"]) if page else ""
    excerpt_norm = normalize_for_match(excerpt) if isinstance(excerpt, str) else ""

    add(
        "page_present",
        page is not None,
        f"Source page {page_number!r} does not exist." if page is None else "Source page exists.",
    )
    add(
        "source_excerpt_present",
        bool(excerpt_norm),
        "Source excerpt is missing." if not excerpt_norm else "Source excerpt is present.",
    )
    add(
        "answer_in_lesson",
        contains_phrase(full_norm, answer_norm),
        (
            "Answer is not grounded in the supplied lesson."
            if not contains_phrase(full_norm, answer_norm)
            else "Answer appears in the lesson."
        ),
    )
    add(
        "answer_on_page",
        bool(page_norm) and contains_phrase(page_norm, answer_norm),
        (
            "Answer does not appear on the cited page."
            if not page_norm or not contains_phrase(page_norm, answer_norm)
            else "Answer appears on the cited page."
        ),
    )
    add(
        "answer_in_excerpt",
        bool(excerpt_norm) and contains_phrase(excerpt_norm, answer_norm),
        (
            "Answer does not appear in the source excerpt."
            if not excerpt_norm or not contains_phrase(excerpt_norm, answer_norm)
            else "Answer appears in the source excerpt."
        ),
    )
    add(
        "source_excerpt_on_page",
        bool(page_norm) and bool(excerpt_norm) and excerpt_norm in page_norm,
        (
            "Source excerpt does not appear on the cited page."
            if not page_norm or not excerpt_norm or excerpt_norm not in page_norm
            else "Source excerpt appears on the cited page."
        ),
    )

    term = candidate.get("term", "")
    is_pronoun = isinstance(term, str) and term.casefold() in PRONOUN_TERMS
    add(
        "question_term_not_pronoun",
        not is_pronoun,
        (
            "Question refers to a pronoun rather than a lesson term."
            if is_pronoun
            else "Question term is specific."
        ),
    )
    is_generic = answer_norm in GENERIC_ANSWERS
    is_too_short = len(answer.strip()) < config["generation"]["min_answer_characters"]
    add(
        "answer_not_generic",
        not is_generic and not is_too_short,
        (
            "Answer is too generic or too short."
            if is_generic or is_too_short
            else "Answer is specific."
        ),
    )
    add(
        "question_not_equal_answer",
        normalize_for_match(question) != answer_norm,
        "Question and answer are identical.",
    )
    add(
        "answer_length",
        len(answer) <= config["generation"]["max_answer_characters"],
        "Answer is too long.",
    )
    add(
        "question_length",
        len(question) <= 300,
        "Question is too long.",
    )

    return {
        "grounded": all(check["passed"] for check in checks),
        "checks": checks,
        "reasons": reasons,
    }
