"""Run an end-to-end demonstration of the flashcard generation service."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config
from src.errors import GroundingError
from src.pipeline import export_deck, generate_deck, review_deck
from src.storage import DeckStore

ROOT = Path(__file__).resolve().parent
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def main() -> int:
    lines: list[str] = []

    def emit(text: str = "") -> None:
        lines.append(text)
        print(text)

    config = load_config()
    with tempfile.TemporaryDirectory(prefix="flashcards-demo-") as temp:
        store = DeckStore(Path(temp) / "var")
        exports = Path(temp) / "exports"

        emit("Study Flashcard Generation Service - Demo")
        emit("=" * 46)
        emit("Rule-based generation, grounding checks, page references and teacher review.")
        emit()

        deck, deck_path = generate_deck(
            ROOT / "data" / "lessons" / "photosynthesis.json",
            config=config,
            store=store,
            deck_id="DECK-DEMO-PHOTOSYNTHESIS",
            now=FIXED_NOW,
        )
        emit("1. Generate a deck")
        emit("-" * 46)
        emit(
            f"Lesson: {deck['lesson']['title']} ({deck['lesson']['subject']}), "
            f"{deck['lesson']['page_count']} pages"
        )
        summary = deck["summary"]
        emit(
            "Candidates: {candidate_count}; accepted: {accepted_count}; "
            "rejected: {rejected_count}; duplicates: {duplicate_count}".format(**summary)
        )
        emit(f"Quality: {deck['quality_status']}")
        for card in deck["cards"][:5]:
            emit(
                f"  {card['card_id']} p.{card['page']} "
                f"Q: {card['question']} | A: {card['answer']}"
            )
        emit()

        emit("2. Teacher review, edit and override")
        emit("-" * 46)
        review_deck(
            deck_path,
            action="approve",
            card_id="FC-001",
            actor="Ms. Rahman",
            note="Clear definition.",
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        review_deck(
            deck_path,
            action="approve",
            card_id="FC-002",
            actor="Ms. Rahman",
            note="Accurate and useful.",
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        review_deck(
            deck_path,
            action="edit",
            card_id="FC-003",
            question="What does photosynthesis require?",
            answer="sunlight, water and carbon dioxide",
            actor="Ms. Rahman",
            note="Clarified wording.",
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        review_deck(
            deck_path,
            action="approve",
            card_id="FC-003",
            actor="Ms. Rahman",
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        review_deck(
            deck_path,
            action="reject",
            card_id="FC-004",
            actor="Ms. Rahman",
            note="Keep the deck focused on core concepts.",
            config=config,
            store=store,
            now=FIXED_NOW,
        )

        try:
            review_deck(
                deck_path,
                action="edit",
                card_id="FC-005",
                question="What are chloroplasts?",
                answer="the process that happens inside the moon",
                actor="Ms. Rahman",
                config=config,
                store=store,
                now=FIXED_NOW,
            )
        except GroundingError as exc:
            reasons = exc.details.get("reasons", []) if isinstance(exc.details, dict) else []
            emit("Unsupported edit rejected:")
            for reason in reasons:
                emit(f"  - {reason}")

        review_deck(
            deck_path,
            action="edit",
            card_id="FC-005",
            question="What are chloroplasts?",
            answer="the process that happens inside the moon",
            actor="Ms. Rahman",
            note="Explicit teacher override for demonstration.",
            allow_unsupported=True,
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        review_deck(
            deck_path,
            action="approve",
            card_id="FC-005",
            actor="Ms. Rahman",
            note="Teacher accepts responsibility for this override.",
            config=config,
            store=store,
            now=FIXED_NOW,
        )
        reviewed = store.load_deck(deck_path)
        review_summary = reviewed["review_summary"]
        emit(
            "Review state: pending={pending}; approved={approved}; "
            "rejected={rejected}; overrides={overrides}".format(**review_summary)
        )
        emit(f"Quality after override: {reviewed['quality_status']}")
        emit()

        emit("3. Export approved cards")
        emit("-" * 46)
        csv_path, _, count = export_deck(
            deck_path,
            format_name="csv",
            out_path=exports / "approved.csv",
            config=config,
            store=store,
        )
        emit(f"Default approved export: {count} grounded cards (overrides excluded).")
        emit("CSV content:")
        for line in csv_path.read_text(encoding="utf-8").splitlines():
            emit(f"  {line}")
        emit()

        json_path, _, override_count = export_deck(
            deck_path,
            format_name="json",
            out_path=exports / "approved_with_overrides.json",
            include_overrides=True,
            config=config,
            store=store,
        )
        override_payload = json.loads(json_path.read_text(encoding="utf-8"))
        flagged = [
            card["card_id"] for card in override_payload["cards"] if card.get("override")
        ]
        emit(
            f"Explicit override export: {override_count} cards; "
            f"flagged override card(s): {', '.join(flagged) or 'none'}"
        )
        emit()

        emit("4. Rejection filter and duplicate checker")
        emit("-" * 46)
        edge_deck, _ = generate_deck(
            ROOT / "data" / "lessons" / "grounding_edge_cases.txt",
            config=config,
            store=store,
            deck_id="DECK-DEMO-EDGE",
            now=FIXED_NOW,
        )
        emit(
            f"Grounding edge cases: accepted {edge_deck['summary']['accepted_count']}; "
            f"rejected {edge_deck['summary']['rejected_count']}"
        )
        for rejected in edge_deck["rejected_candidates"]:
            emit(
                f"  Rejected {rejected['candidate_id']} p.{rejected['page']}: "
                f"{'; '.join(rejected['reasons'])}"
            )

        repeated_deck, _ = generate_deck(
            ROOT / "data" / "lessons" / "repeated_practice.txt",
            config=config,
            store=store,
            deck_id="DECK-DEMO-REPEATED",
            now=FIXED_NOW,
        )
        emit(
            f"Repeated practice: accepted {repeated_deck['summary']['accepted_count']}; "
            f"duplicates {repeated_deck['summary']['duplicate_count']}"
        )
        for duplicate in repeated_deck["duplicates"]:
            emit(
                f"  {duplicate['candidate_id']} duplicates {duplicate['duplicate_of']} "
                f"(similarity {duplicate['similarity']:.2f})"
            )
        emit()

        emit("5. Historical lesson with date cards")
        emit("-" * 46)
        history_deck, _ = generate_deck(
            ROOT / "data" / "lessons" / "ancient_egypt.txt",
            config=config,
            store=store,
            deck_id="DECK-DEMO-EGYPT",
            now=FIXED_NOW,
        )
        date_cards = [
            card for card in history_deck["cards"] if card["question"].startswith("When ")
        ]
        for card in date_cards:
            emit(f"  {card['card_id']} p.{card['page']} {card['question']} -> {card['answer']}")
        emit()

        emit("6. Failure log (lesson text is not logged)")
        emit("-" * 46)
        records = store.read_failures(limit=10)
        emit(f"Records: {len(records)}")
        for record in records:
            detail = record.get("event")
            if record.get("candidate_id"):
                detail += f" candidate={record['candidate_id']}"
            if record.get("card_id"):
                detail += f" card={record['card_id']}"
            if record.get("overridden") is not None:
                detail += f" overridden={record['overridden']}"
            reasons = record.get("reasons", [])
            if reasons:
                detail += f" - {'; '.join(reasons)}"
            emit(f"  {detail}")
        emit()

        emit("Demo complete.")
        emit(
            "The default export contains only approved, grounded, non-override cards. "
            "Unsupported teacher overrides are visible but excluded unless explicitly requested."
        )

    transcript = "\n".join(lines) + "\n"
    output_dir = ROOT / "outputs"
    output_dir.mkdir(exist_ok=True)
    (output_dir / "demo_transcript.md").write_text(transcript, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
