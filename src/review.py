"""Teacher review, editing and explicit override handling."""

from __future__ import annotations

from datetime import datetime

from .deck import refresh_deck_state, utc_timestamp
from .errors import GroundingError, ReviewError
from .validator import validate_candidate


def find_card(deck: dict, card_id: str) -> dict:
    if not isinstance(card_id, str) or not card_id.strip():
        raise ReviewError("Card id is required.", field="card_id")
    cards = deck.get("cards")
    if not isinstance(cards, list):
        raise ReviewError("Deck cards are missing.", field="cards")
    for card in cards:
        if card.get("card_id") == card_id:
            return card
    raise ReviewError(f"Card not found: {card_id}", field="card_id")


def approve_card(
    deck: dict,
    card_id: str,
    *,
    actor: str = "teacher",
    note: str = "",
    now: datetime | None = None,
) -> dict:
    card = find_card(deck, card_id)
    actor = _clean_actor(actor)
    note = _clean_note(note)
    if card.get("status") == "approved":
        raise ReviewError("Card is already approved.", field="status")
    grounding = card.get("grounding", {})
    if grounding.get("grounded") is not True and card.get("override") is not True:
        raise ReviewError(
            "Cannot approve a card that failed grounding checks.",
            field="grounding",
            details={"reasons": grounding.get("reasons", [])},
        )
    timestamp = utc_timestamp(now)
    card["status"] = "approved"
    card["reviewed_by"] = actor
    card["reviewed_at"] = timestamp
    _record(deck, card, "approve", actor, note, timestamp)
    refresh_deck_state(deck)
    deck["updated_at"] = timestamp
    return card


def reject_card(
    deck: dict,
    card_id: str,
    *,
    actor: str = "teacher",
    note: str = "",
    now: datetime | None = None,
) -> dict:
    card = find_card(deck, card_id)
    actor = _clean_actor(actor)
    note = _clean_note(note)
    if card.get("status") == "rejected":
        raise ReviewError("Card is already rejected.", field="status")
    timestamp = utc_timestamp(now)
    card["status"] = "rejected"
    card["reviewed_by"] = actor
    card["reviewed_at"] = timestamp
    _record(deck, card, "reject", actor, note, timestamp)
    refresh_deck_state(deck)
    deck["updated_at"] = timestamp
    return card


def edit_card(
    deck: dict,
    card_id: str,
    *,
    question: str,
    answer: str,
    config: dict,
    actor: str = "teacher",
    note: str = "",
    allow_unsupported: bool = False,
    now: datetime | None = None,
) -> dict:
    card = find_card(deck, card_id)
    actor = _clean_actor(actor)
    note = _clean_note(note)
    question = _clean_field(question, "question", 300)
    max_answer = config["generation"]["max_answer_characters"]
    answer = _clean_field(answer, "answer", max_answer)

    lesson = deck.get("lesson")
    if not isinstance(lesson, dict):
        raise ReviewError("Deck lesson is missing.", field="lesson")
    candidate = {
        "question": question,
        "answer": answer,
        "page": card.get("page"),
        "source_excerpt": card.get("source_excerpt"),
        "term": card.get("term"),
    }
    validation = validate_candidate(candidate, lesson, config)
    if not validation["grounded"] and not allow_unsupported:
        raise GroundingError(
            "Edited card is not grounded in the supplied lesson.",
            field="answer",
            details={
                "reasons": validation["reasons"],
                "checks": validation["checks"],
            },
        )

    previous_question = card.get("question")
    previous_answer = card.get("answer")
    timestamp = utc_timestamp(now)
    card["question"] = question
    card["answer"] = answer
    card["grounding"] = validation
    card["status"] = "pending"
    card["revision"] = int(card.get("revision", 0)) + 1
    card["edited_by"] = actor
    card["edited_at"] = timestamp
    for key in ("reviewed_by", "reviewed_at"):
        card.pop(key, None)
    if validation["grounded"]:
        card["override"] = False
        for key in ("override_reasons", "override_by", "override_at"):
            card.pop(key, None)
    else:
        card["override"] = True
        card["override_reasons"] = validation["reasons"]
        card["override_by"] = actor
        card["override_at"] = timestamp

    _record(
        deck,
        card,
        "edit",
        actor,
        note,
        timestamp,
        changes={
            "question": {"from": previous_question, "to": question},
            "answer": {"from": previous_answer, "to": answer},
        },
        grounded=validation["grounded"],
        override=card["override"],
    )
    refresh_deck_state(deck)
    deck["updated_at"] = timestamp
    return card


def _record(
    deck: dict,
    card: dict,
    action: str,
    actor: str,
    note: str,
    timestamp: str,
    **extra: object,
) -> None:
    entry = {
        "action": action,
        "actor": actor,
        "note": note,
        "timestamp_utc": timestamp,
        "revision": card.get("revision", 0),
        **extra,
    }
    card.setdefault("review_history", []).append(entry)
    deck.setdefault("review_history", []).append({"card_id": card["card_id"], **entry})


def _clean_actor(actor: object) -> str:
    if not isinstance(actor, str) or not actor.strip():
        raise ReviewError("Reviewer name is required.", field="actor")
    actor = actor.strip()
    if len(actor) > 80:
        raise ReviewError("Reviewer name must be 80 characters or fewer.", field="actor")
    return actor


def _clean_note(note: object) -> str:
    if note is None:
        return ""
    if not isinstance(note, str):
        raise ReviewError("Review note must be text.", field="note")
    note = note.strip()
    if len(note) > 500:
        raise ReviewError("Review note must be 500 characters or fewer.", field="note")
    return note


def _clean_field(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ReviewError(f"Edited {field} is required.", field=field)
    value = value.strip()
    if len(value) > limit:
        raise ReviewError(
            f"Edited {field} must be {limit} characters or fewer.",
            field=field,
        )
    return value
