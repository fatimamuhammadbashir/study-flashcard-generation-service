"""Deck storage, teacher export and failure logging."""

from __future__ import annotations

import csv
import io
import json
import os
import re
from pathlib import Path

from .config import PROJECT_ROOT
from .deck import REVIEW_STATUSES, utc_timestamp
from .errors import ExportError, StorageError

DECK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,80}$")
EXPORT_STATUSES = {"approved", "all", "pending", "rejected"}


class DeckStore:
    def __init__(
        self,
        root: str | Path | None = None,
        *,
        decks_dir: str | Path | None = None,
        failure_log: str | Path | None = None,
    ) -> None:
        base = Path(root) if root else PROJECT_ROOT / "var"
        self.root = base
        self.decks_dir = Path(decks_dir) if decks_dir else base / "decks"
        self.failure_log = (
            Path(failure_log) if failure_log else base / "logs" / "failures.jsonl"
        )

    @classmethod
    def from_config(cls, config: dict) -> "DeckStore":
        return cls(
            decks_dir=_resolve_config_path(config["storage"]["decks_dir"]),
            failure_log=_resolve_config_path(config["storage"]["failure_log"]),
        )

    def save_deck(self, deck: dict, path: str | Path | None = None) -> Path:
        validate_deck(deck)
        deck_id = self._deck_id(deck.get("deck_id"))
        target = Path(path) if path else self.decks_dir / f"{deck_id}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        try:
            temporary.write_text(
                json.dumps(deck, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            os.replace(temporary, target)
        except OSError as exc:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
            raise StorageError(
                f"Could not save deck: {target.name}",
                details=str(exc),
            ) from None
        return target

    def load_deck(self, path: str | Path) -> dict:
        deck_path = Path(path)
        try:
            text = deck_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise StorageError(f"Deck file not found: {deck_path.name}", field="deck") from None
        except OSError as exc:
            raise StorageError(f"Could not read deck: {deck_path.name}", details=str(exc)) from None
        try:
            deck = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StorageError(
                f"Deck file is not valid JSON: {deck_path.name}",
                details=f"line {exc.lineno}, column {exc.colno}",
            ) from None
        if not isinstance(deck, dict):
            raise StorageError(f"Deck file is not an object: {deck_path.name}")
        validate_deck(deck)
        return deck

    def load_deck_by_id(self, deck_id: str) -> dict:
        """Load one saved deck by its validated identifier."""
        return self.load_deck(self.decks_dir / f"{self._deck_id(deck_id)}.json")

    def list_decks(self, limit: int = 20) -> list[dict]:
        """Return summary metadata for saved decks, newest first."""
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise StorageError("Limit must be a positive whole number.", field="limit")
        if not self.decks_dir.exists():
            return []
        summaries: list[dict] = []
        for path in self.decks_dir.glob("*.json"):
            if not path.is_file():
                continue
            try:
                deck = self.load_deck(path)
            except StorageError:
                continue
            summaries.append(deck_summary(deck))
        summaries.sort(key=lambda item: item.get("updated_at") or "", reverse=True)
        return summaries[:limit]

    def count_decks(self) -> int:
        if not self.decks_dir.exists():
            return 0
        return sum(1 for path in self.decks_dir.glob("*.json") if path.is_file())

    def log_generation_failures(self, deck: dict) -> None:
        for candidate in deck.get("rejected_candidates", []):
            self._append(
                {
                    "timestamp_utc": utc_timestamp(),
                    "deck_id": deck.get("deck_id"),
                    "event": "generation_rejected",
                    "candidate_id": candidate.get("candidate_id"),
                    "page": candidate.get("page"),
                    "rule": candidate.get("rule"),
                    "reasons": candidate.get("reasons", []),
                }
            )
        for duplicate in deck.get("duplicates", []):
            self._append(
                {
                    "timestamp_utc": utc_timestamp(),
                    "deck_id": deck.get("deck_id"),
                    "event": "duplicate",
                    "candidate_id": duplicate.get("candidate_id"),
                    "duplicate_of": duplicate.get("duplicate_of"),
                    "similarity": duplicate.get("similarity"),
                }
            )

    def log_unsupported_edit(
        self,
        deck: dict,
        card_id: str,
        reasons: list[str],
        actor: str,
        *,
        overridden: bool,
    ) -> None:
        self._append(
            {
                "timestamp_utc": utc_timestamp(),
                "deck_id": deck.get("deck_id"),
                "event": "unsupported_edit",
                "card_id": card_id,
                "actor": actor,
                "overridden": bool(overridden),
                "reasons": reasons,
            }
        )

    def read_failures(self, limit: int = 20) -> list[dict]:
        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise StorageError("Limit must be a positive whole number.", field="limit")
        if not self.failure_log.exists():
            return []
        try:
            lines = self.failure_log.read_text(encoding="utf-8").splitlines()
        except OSError as exc:
            raise StorageError("Could not read failure log.", details=str(exc)) from None
        records: list[dict] = []
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                records.append(record)
        return records[-limit:]

    def export_deck(
        self,
        deck: dict,
        *,
        format_name: str,
        path: str | Path,
        status: str = "approved",
        include_overrides: bool = False,
    ) -> Path:
        cards = self._export_cards(
            deck,
            format_name=format_name,
            status=status,
            include_overrides=include_overrides,
        )
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            if format_name == "csv":
                target.write_text(
                    self._csv_text(cards),
                    encoding="utf-8",
                    newline="",
                )
            elif format_name == "md":
                target.write_text(
                    self._markdown_text(deck, cards, status, include_overrides),
                    encoding="utf-8",
                )
            else:
                target.write_text(
                    self._json_text(deck, cards, status, include_overrides),
                    encoding="utf-8",
                )
        except OSError as exc:
            raise ExportError(
                f"Could not export {format_name.upper()}: {target.name}",
                details=str(exc),
            ) from None
        return target

    def render_export(
        self,
        deck: dict,
        *,
        format_name: str,
        status: str = "approved",
        include_overrides: bool = False,
    ) -> str:
        """Render an export to text without writing a file."""
        cards = self._export_cards(
            deck,
            format_name=format_name,
            status=status,
            include_overrides=include_overrides,
        )
        if format_name == "csv":
            return self._csv_text(cards)
        if format_name == "md":
            return self._markdown_text(deck, cards, status, include_overrides)
        return self._json_text(deck, cards, status, include_overrides)

    @staticmethod
    def _export_cards(
        deck: dict,
        *,
        format_name: str,
        status: str,
        include_overrides: bool,
    ) -> list[dict]:
        if format_name not in {"csv", "md", "json"}:
            raise ExportError("Export format must be csv, md or json.", field="format")
        if status not in EXPORT_STATUSES:
            raise ExportError(
                "Status must be approved, all, pending or rejected.",
                field="status",
            )
        cards = select_cards(deck, status, include_overrides=include_overrides)
        if not cards:
            raise ExportError(
                f"No grounded cards with status '{status}' to export.",
                field="status",
            )
        return cards

    @staticmethod
    def _csv_text(cards: list[dict]) -> str:
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(
            buffer,
            fieldnames=[
                "card_id",
                "question",
                "answer",
                "page",
                "source_excerpt",
                "status",
                "override",
            ],
        )
        writer.writeheader()
        for card in cards:
            writer.writerow({key: card.get(key, "") for key in writer.fieldnames})
        return buffer.getvalue()

    @staticmethod
    def _markdown_text(
        deck: dict,
        cards: list[dict],
        status: str,
        include_overrides: bool,
    ) -> str:
        lesson = deck.get("lesson", {})
        lines = [
            f"# Flashcards: {lesson.get('title', 'Lesson')}",
            "",
            f"- Deck: `{deck.get('deck_id')}`",
            f"- Subject: {lesson.get('subject', 'General')}",
            f"- Cards: {len(cards)}",
            f"- Status filter: {status}",
            f"- Overrides included: {'yes' if include_overrides else 'no'}",
            "",
        ]
        for card in cards:
            lines.extend(
                [
                    f"## {card['card_id']} - Page {card['page']}",
                    "",
                    f"**Q:** {card['question']}",
                    "",
                    f"**A:** {card['answer']}",
                    "",
                    f"> Source: {card['source_excerpt']}",
                    "",
                ]
            )
            if card.get("override") is True:
                lines.extend(
                    [
                        "> Teacher override: grounding checks did not pass. "
                        "Review before classroom use.",
                        "",
                    ]
                )
        return "\n".join(lines)

    @staticmethod
    def _json_text(
        deck: dict,
        cards: list[dict],
        status: str,
        include_overrides: bool,
    ) -> str:
        payload = {
            "deck_id": deck.get("deck_id"),
            "lesson": deck.get("lesson"),
            "exported_at": utc_timestamp(),
            "export": {
                "status": status,
                "include_overrides": include_overrides,
                "card_count": len(cards),
            },
            "cards": cards,
        }
        return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    def _append(self, record: dict) -> None:
        self.failure_log.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.failure_log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as exc:
            raise StorageError("Could not append to failure log.", details=str(exc)) from None

    @staticmethod
    def _deck_id(value: object) -> str:
        if not isinstance(value, str) or not DECK_ID_RE.match(value):
            raise StorageError(
                "Invalid deck_id. Use letters, numbers, hyphens and underscores only.",
                field="deck_id",
            )
        return value


def select_cards(
    deck: dict,
    status: str,
    *,
    include_overrides: bool = False,
) -> list[dict]:
    """Select exportable cards, excluding unsupported overrides by default."""
    if status not in EXPORT_STATUSES:
        raise ExportError(
            "Status must be approved, all, pending or rejected.",
            field="status",
        )
    selected: list[dict] = []
    for card in deck.get("cards", []):
        if status != "all" and card.get("status") != status:
            continue
        grounding = card.get("grounding")
        grounded = isinstance(grounding, dict) and grounding.get("grounded") is True
        override = card.get("override") is True
        if override and not include_overrides:
            continue
        if not grounded and not (override and include_overrides):
            continue
        selected.append(card)
    return selected


def deck_summary(deck: dict) -> dict:
    """Build the compact deck record used by list endpoints."""
    lesson = deck.get("lesson") if isinstance(deck.get("lesson"), dict) else {}
    summary = deck.get("summary") if isinstance(deck.get("summary"), dict) else {}
    review = (
        deck.get("review_summary")
        if isinstance(deck.get("review_summary"), dict)
        else {}
    )
    cards = deck.get("cards") if isinstance(deck.get("cards"), list) else []
    return {
        "deck_id": deck.get("deck_id"),
        "title": lesson.get("title"),
        "subject": lesson.get("subject"),
        "source": lesson.get("source"),
        "page_count": lesson.get("page_count"),
        "created_at": deck.get("created_at"),
        "updated_at": deck.get("updated_at"),
        "quality_status": deck.get("quality_status"),
        "card_count": len(cards),
        "review_summary": review,
        "pages_covered": summary.get("pages_covered", []),
        "candidate_count": summary.get("candidate_count", 0),
        "rejected_count": summary.get("rejected_count", 0),
        "duplicate_count": summary.get("duplicate_count", 0),
    }


def validate_deck(deck: dict) -> None:
    """Validate the shape of a deck before saving, loading or exporting."""
    if not isinstance(deck, dict):
        raise StorageError("Deck must be an object.", field="deck")
    for key in ("deck_id", "lesson", "cards", "summary", "review_summary"):
        if key not in deck:
            raise StorageError(f"Deck is missing required key: {key}", field="deck")
    DeckStore._deck_id(deck.get("deck_id"))
    if not isinstance(deck.get("summary"), dict):
        raise StorageError("Deck summary must be an object.", field="summary")
    if not isinstance(deck.get("review_summary"), dict):
        raise StorageError("Deck review_summary must be an object.", field="review_summary")

    lesson = deck.get("lesson")
    if not isinstance(lesson, dict):
        raise StorageError("Deck lesson must be an object.", field="lesson")
    for key in ("title", "subject", "source", "full_text"):
        if not isinstance(lesson.get(key), str) or not lesson[key].strip():
            raise StorageError(f"Deck lesson.{key} must be a non-empty string.", field="lesson")
    pages = lesson.get("pages")
    if not isinstance(pages, list) or not pages:
        raise StorageError("Deck lesson.pages must be a non-empty list.", field="lesson")
    page_numbers: set[int] = set()
    for index, page in enumerate(pages):
        if not isinstance(page, dict):
            raise StorageError(f"Deck lesson.pages[{index}] must be an object.", field="lesson")
        page_number = page.get("page")
        if not isinstance(page_number, int) or isinstance(page_number, bool) or page_number < 1:
            raise StorageError(
                f"Deck lesson.pages[{index}].page must be a positive whole number.",
                field="lesson",
            )
        if page_number in page_numbers:
            raise StorageError(f"Duplicate deck lesson page: {page_number}", field="lesson")
        if not isinstance(page.get("text"), str) or not page["text"].strip():
            raise StorageError(
                f"Deck lesson.pages[{index}].text must be a non-empty string.",
                field="lesson",
            )
        page_numbers.add(page_number)

    cards = deck.get("cards")
    if not isinstance(cards, list):
        raise StorageError("Deck cards must be a list.", field="cards")
    seen_cards: set[str] = set()
    for index, card in enumerate(cards):
        if not isinstance(card, dict):
            raise StorageError(f"Deck cards[{index}] must be an object.", field="cards")
        card_id = card.get("card_id")
        if not isinstance(card_id, str) or not card_id.strip():
            raise StorageError(f"Deck cards[{index}].card_id is required.", field="cards")
        if card_id in seen_cards:
            raise StorageError(f"Duplicate card_id: {card_id}", field="cards")
        seen_cards.add(card_id)
        for key in ("question", "answer", "source_excerpt"):
            if not isinstance(card.get(key), str) or not card[key].strip():
                raise StorageError(
                    f"Deck cards[{index}].{key} must be a non-empty string.",
                    field="cards",
                )
        if (
            not isinstance(card.get("page"), int)
            or isinstance(card.get("page"), bool)
            or card["page"] not in page_numbers
        ):
            raise StorageError(
                f"Deck cards[{index}].page does not match a lesson page.",
                field="cards",
            )
        if card.get("status") not in REVIEW_STATUSES:
            raise StorageError(
                f"Deck cards[{index}].status is invalid.",
                field="cards",
            )
        grounding = card.get("grounding")
        if not isinstance(grounding, dict) or not isinstance(grounding.get("grounded"), bool):
            raise StorageError(
                f"Deck cards[{index}].grounding must include a boolean grounded flag.",
                field="cards",
            )
        if not isinstance(card.get("override", False), bool):
            raise StorageError(f"Deck cards[{index}].override must be boolean.", field="cards")

    for key in ("rejected_candidates", "duplicates", "review_history"):
        if key in deck and not isinstance(deck[key], list):
            raise StorageError(f"Deck {key} must be a list.", field="deck")


def _resolve_config_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path
