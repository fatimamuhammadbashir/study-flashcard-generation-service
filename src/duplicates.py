"""Duplicate detection for generated flashcards."""

from __future__ import annotations

from .text_processing import jaccard_similarity, normalize_for_match


def similarity(left: dict, right: dict) -> float:
    left_question = left.get("question", "")
    right_question = right.get("question", "")
    left_answer = left.get("answer", "")
    right_answer = right.get("answer", "")
    if (
        normalize_for_match(left_question) == normalize_for_match(right_question)
        and normalize_for_match(left_answer) == normalize_for_match(right_answer)
    ):
        return 1.0
    combined = jaccard_similarity(
        f"{left_question} {left_answer}",
        f"{right_question} {right_answer}",
    )
    question = jaccard_similarity(left_question, right_question)
    answer = jaccard_similarity(left_answer, right_answer)
    return round(max(combined, (question + answer) / 2), 4)


def find_duplicate(candidate: dict, accepted: list[dict], threshold: float) -> dict | None:
    best: dict | None = None
    for card in accepted:
        score = similarity(candidate, card)
        if score >= threshold and (best is None or score > best["similarity"]):
            best = {
                "duplicate": True,
                "duplicate_of": card["card_id"],
                "similarity": score,
                "reason": f"Similarity {score:.2f} is at or above {threshold:.2f}.",
            }
    return best


def find_all_duplicates(cards: list[dict], threshold: float) -> list[dict]:
    duplicates: list[dict] = []
    accepted: list[dict] = []
    for card in cards:
        match = find_duplicate(card, accepted, threshold)
        if match:
            duplicates.append({**match, "card": card.get("card_id")})
        else:
            accepted.append(card)
    return duplicates
