"""End-to-end generation, review and export pipeline."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .config import load_config
from .deck import build_deck, refresh_deck_state
from .errors import GroundingError, ReviewError
from .generator import generate_candidates
from .lesson_input import load_lesson_file
from .review import approve_card, edit_card, reject_card
from .storage import DeckStore, select_cards
from .validator import validate_candidate


def generate_deck(
    lesson_path: str | Path,
    *,
    config: dict | None = None,
    store: DeckStore | None = None,
    deck_path: str | Path | None = None,
    deck_id: str | None = None,
    now: datetime | None = None,
) -> tuple[dict, Path]:
    """Load a lesson, generate cards, save the deck and log failures."""
    cfg = config or load_config()
    store = store or DeckStore.from_config(cfg)
    lesson = load_lesson_file(lesson_path, cfg)
    return generate_deck_from_lesson(
        lesson,
        config=cfg,
        store=store,
        deck_path=deck_path,
        deck_id=deck_id,
        now=now,
    )


def generate_deck_from_lesson(
    lesson: dict,
    *,
    config: dict | None = None,
    store: DeckStore | None = None,
    deck_path: str | Path | None = None,
    deck_id: str | None = None,
    now: datetime | None = None,
) -> tuple[dict, Path]:
    """Generate, save and log a deck from an already parsed lesson."""
    cfg = config or load_config()
    store = store or DeckStore.from_config(cfg)
    candidates = generate_candidates(lesson, cfg)
    deck = build_deck(lesson, candidates, cfg, deck_id=deck_id, now=now)
    path = store.save_deck(deck, deck_path)
    store.log_generation_failures(deck)
    return deck, path


def refresh_grounding(deck: dict, config: dict) -> dict:
    """Revalidate every card against the lesson snapshot stored in the deck."""
    lesson = deck.get("lesson")
    if not isinstance(lesson, dict):
        raise ReviewError("Deck lesson is missing.", field="lesson")
    for card in deck.get("cards", []):
        candidate = {
            "question": card.get("question"),
            "answer": card.get("answer"),
            "page": card.get("page"),
            "source_excerpt": card.get("source_excerpt"),
            "term": card.get("term"),
        }
        card["grounding"] = validate_candidate(candidate, lesson, config)
    return refresh_deck_state(deck)


def review_deck(
    deck_path: str | Path,
    *,
    action: str,
    card_id: str,
    question: str | None = None,
    answer: str | None = None,
    actor: str = "teacher",
    note: str = "",
    allow_unsupported: bool = False,
    config: dict | None = None,
    store: DeckStore | None = None,
    now: datetime | None = None,
) -> tuple[dict, dict]:
    """Apply one teacher action, persist the deck and log rejected overrides."""
    cfg = config or load_config()
    store = store or DeckStore.from_config(cfg)
    deck = store.load_deck(deck_path)

    if action == "approve":
        card = approve_card(deck, card_id, actor=actor, note=note, now=now)
    elif action == "reject":
        card = reject_card(deck, card_id, actor=actor, note=note, now=now)
    elif action == "edit":
        if question is None or answer is None:
            raise ReviewError(
                "An edit requires both --question and --answer.",
                field="edit",
            )
        try:
            card = edit_card(
                deck,
                card_id,
                question=question,
                answer=answer,
                config=cfg,
                actor=actor,
                note=note,
                allow_unsupported=allow_unsupported,
                now=now,
            )
        except GroundingError as exc:
            reasons = exc.details.get("reasons", []) if isinstance(exc.details, dict) else []
            store.log_unsupported_edit(
                deck,
                card_id,
                reasons,
                actor,
                overridden=False,
            )
            raise
        if card.get("override") is True:
            store.log_unsupported_edit(
                deck,
                card_id,
                card.get("override_reasons", []),
                actor,
                overridden=True,
            )
    else:
        raise ReviewError(
            "Review action must be approve, reject or edit.",
            field="action",
        )

    store.save_deck(deck, deck_path)
    return deck, card


def export_deck(
    deck_path: str | Path,
    *,
    format_name: str,
    out_path: str | Path,
    status: str = "approved",
    include_overrides: bool = False,
    config: dict | None = None,
    store: DeckStore | None = None,
) -> tuple[Path, dict, int]:
    """Revalidate the deck, then export the selected cards."""
    cfg = config or load_config()
    store = store or DeckStore.from_config(cfg)
    deck = store.load_deck(deck_path)
    refresh_grounding(deck, cfg)
    cards = select_cards(deck, status, include_overrides=include_overrides)
    path = store.export_deck(
        deck,
        format_name=format_name,
        path=out_path,
        status=status,
        include_overrides=include_overrides,
    )
    return path, deck, len(cards)
