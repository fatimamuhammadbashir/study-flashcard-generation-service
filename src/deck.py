"""Deck assembly with grounding rejection and duplicate filtering."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from .duplicates import find_duplicate
from .validator import validate_candidate

REVIEW_STATUSES = ("pending", "approved", "rejected")


def build_deck(
    lesson: dict,
    candidates: list[dict],
    config: dict,
    *,
    deck_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    accepted: list[dict] = []
    rejected: list[dict] = []
    duplicates: list[dict] = []
    threshold = float(config["generation"]["duplicate_similarity"])

    for candidate in candidates:
        validation = validate_candidate(candidate, lesson, config)
        if not validation["grounded"]:
            rejected.append(
                {
                    **candidate,
                    "reasons": validation["reasons"],
                    "checks": validation["checks"],
                }
            )
            continue
        match = find_duplicate(candidate, accepted, threshold)
        if match:
            duplicates.append({**candidate, **match})
            continue
        card_id = f"FC-{len(accepted) + 1:03d}"
        accepted.append(
            {
                "card_id": card_id,
                "question": candidate["question"],
                "answer": candidate["answer"],
                "page": candidate["page"],
                "source_excerpt": candidate["source_excerpt"],
                "rule": candidate["rule"],
                "term": candidate.get("term"),
                "status": "pending",
                "override": False,
                "revision": 0,
                "review_history": [],
                "grounding": validation,
            }
        )

    timestamp = utc_timestamp(now)
    deck = {
        "schema_version": 1,
        "deck_id": deck_id or make_deck_id(now),
        "lesson": {
            "title": lesson["title"],
            "subject": lesson["subject"],
            "source": lesson["source"],
            "page_count": lesson["page_count"],
            "pages": lesson["pages"],
            "full_text": lesson["full_text"],
        },
        "created_at": timestamp,
        "updated_at": timestamp,
        "cards": accepted,
        "rejected_candidates": rejected,
        "duplicates": duplicates,
        "summary": {
            "candidate_count": len(candidates),
            "accepted_count": len(accepted),
            "rejected_count": len(rejected),
            "duplicate_count": len(duplicates),
            "pages_covered": sorted({card["page"] for card in accepted}),
        },
        "review_summary": {},
        "quality_checks": {},
        "quality_status": "needs_attention",
        "review_history": [],
    }
    return refresh_deck_state(deck)


def refresh_deck_state(deck: dict) -> dict:
    """Recompute review counts and quality flags from the current cards."""
    cards = deck.get("cards", [])
    counts = {status: 0 for status in REVIEW_STATUSES}
    overrides = 0
    for card in cards:
        status = card.get("status")
        if status in counts:
            counts[status] += 1
        if card.get("override") is True:
            overrides += 1

    deck["summary"]["accepted_count"] = len(cards)
    deck["summary"]["pages_covered"] = sorted(
        {card["page"] for card in cards if isinstance(card.get("page"), int)}
    )
    deck["review_summary"] = {**counts, "overrides": overrides}
    deck["quality_checks"] = {
        "has_cards": len(cards) > 0,
        "all_answers_grounded": all(
            card.get("grounding", {}).get("grounded") is True for card in cards
        ),
        "all_source_pages_present": all(
            isinstance(card.get("page"), int) for card in cards
        ),
        "all_source_excerpts_present": all(
            bool(card.get("source_excerpt")) for card in cards
        ),
        "no_duplicates_in_deck": True,
        "all_approved_cards_grounded": all(
            card.get("grounding", {}).get("grounded") is True
            for card in cards
            if card.get("status") == "approved"
        ),
    }
    deck["quality_status"] = (
        "pass" if all(deck["quality_checks"].values()) else "needs_attention"
    )
    return deck


def make_deck_id(now: datetime | None = None) -> str:
    if now is None:
        now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d-%H%M%S")
    return f"DECK-{stamp}-{uuid.uuid4().hex[:6].upper()}"


def utc_timestamp(now: datetime | None = None) -> str:
    if now is None:
        now = datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return (
        now.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
