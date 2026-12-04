"""Application service for the flashcard browser and JSON API.

The deterministic generator, validator, review rules and storage layer are
reused unchanged. This module only adds text-based lesson parsing, deck
listing and in-memory export rendering for the browser client.
"""

from __future__ import annotations

import re
from pathlib import Path

from .config import PROJECT_ROOT, load_config
from .errors import AppError, StorageError, ValidationError
from .lesson_input import load_lesson_file, parse_lesson_text
from .pipeline import generate_deck_from_lesson, refresh_grounding, review_deck
from .storage import (
    DECK_ID_RE,
    DeckStore,
    deck_summary,
    select_cards,
)
from .text_processing import word_count

LESSON_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,80}$")
DEFAULT_LESSONS_DIR = PROJECT_ROOT / "data" / "lessons"
EXPORT_MEDIA_TYPES = {
    "csv": "text/csv; charset=utf-8",
    "md": "text/markdown; charset=utf-8",
    "json": "application/json; charset=utf-8",
}


class StudyService:
    """Coordinate lesson parsing, deck generation, review and export."""

    def __init__(
        self,
        config: dict,
        store: DeckStore,
        *,
        lessons_dir: str | Path | None = None,
    ) -> None:
        self.config = config
        self.store = store
        self.lessons_dir = (
            Path(lessons_dir) if lessons_dir is not None else DEFAULT_LESSONS_DIR
        )

    def generate_text(
        self,
        text: str,
        *,
        source: str = "pasted-lesson.txt",
        format_name: str = "text",
        title: str | None = None,
        subject: str | None = None,
        deck_id: str | None = None,
    ) -> tuple[dict, Path]:
        lesson = self.parse_text(
            text,
            source=source,
            format_name=format_name,
            title=title,
            subject=subject,
        )
        return generate_deck_from_lesson(
            lesson,
            config=self.config,
            store=self.store,
            deck_id=deck_id,
        )

    def parse_text(
        self,
        text: str,
        *,
        source: str = "pasted-lesson.txt",
        format_name: str = "text",
        title: str | None = None,
        subject: str | None = None,
    ) -> dict:
        if format_name not in {"text", "json"}:
            raise ValidationError(
                "Lesson format must be text or json.",
                field="format",
            )
        source_name = _source_for_format(source, format_name)
        return parse_lesson_text(
            text,
            self.config,
            source=source_name,
            title=title,
            subject=subject,
        )

    def validate_text(
        self,
        text: str,
        *,
        source: str = "pasted-lesson.txt",
        format_name: str = "text",
        title: str | None = None,
        subject: str | None = None,
    ) -> dict:
        lesson = self.parse_text(
            text,
            source=source,
            format_name=format_name,
            title=title,
            subject=subject,
        )
        pages = [
            {
                "page": page["page"],
                "characters": len(page["text"]),
                "words": word_count(page["text"]),
                "preview": _preview(page["text"]),
            }
            for page in lesson["pages"]
        ]
        return {
            "valid": True,
            "title": lesson["title"],
            "subject": lesson["subject"],
            "page_count": lesson["page_count"],
            "characters": lesson["characters"],
            "word_count": lesson["word_count"],
            "pages": pages,
            "limits": {
                "min_characters": self.config["input"]["min_characters"],
                "max_characters": self.config["input"]["max_characters"],
                "max_pages": self.config["input"]["max_pages"],
            },
        }

    def list_lessons(self) -> list[dict]:
        if not self.lessons_dir.exists():
            return []
        lessons: list[dict] = []
        for path in sorted(self.lessons_dir.iterdir(), key=lambda item: item.name.casefold()):
            if not path.is_file():
                continue
            if path.suffix.casefold() not in {".json", ".txt", ".md"}:
                continue
            try:
                lesson = load_lesson_file(path, self.config)
            except AppError:
                continue
            lessons.append(_public_lesson(path, lesson))
        return lessons

    def lesson_detail(self, lesson_id: str) -> dict:
        if not isinstance(lesson_id, str) or not LESSON_ID_RE.match(lesson_id):
            raise StorageError("Unknown sample lesson.", field="lesson")
        paths = self.lessons_dir.iterdir() if self.lessons_dir.exists() else []
        for path in paths:
            if not path.is_file() or path.stem != lesson_id:
                continue
            lesson = load_lesson_file(path, self.config)
            payload = _public_lesson(path, lesson)
            try:
                payload["text"] = path.read_text(encoding="utf-8-sig")
            except OSError as exc:
                raise StorageError(
                    f"Could not read sample lesson: {path.name}",
                    details=str(exc),
                ) from None
            return payload
        raise StorageError(f"Sample lesson not found: {lesson_id}", field="lesson")

    def deck(self, deck_id: str) -> dict:
        deck = self.store.load_deck_by_id(deck_id)
        return refresh_grounding(deck, self.config)

    def decks(self, limit: int = 20) -> list[dict]:
        return self.store.list_decks(limit=limit)

    def review(
        self,
        deck_id: str,
        *,
        action: str,
        card_id: str,
        question: str | None = None,
        answer: str | None = None,
        actor: str = "teacher",
        note: str = "",
        allow_unsupported: bool = False,
    ) -> tuple[dict, dict]:
        _require_deck_id(deck_id)
        return review_deck(
            self.store.decks_dir / f"{deck_id}.json",
            action=action,
            card_id=card_id,
            question=question,
            answer=answer,
            actor=actor,
            note=note,
            allow_unsupported=allow_unsupported,
            config=self.config,
            store=self.store,
        )

    def export(
        self,
        deck_id: str,
        *,
        format_name: str,
        status: str = "approved",
        include_overrides: bool = False,
    ) -> dict:
        deck = self.deck(deck_id)
        content = self.store.render_export(
            deck,
            format_name=format_name,
            status=status,
            include_overrides=include_overrides,
        )
        cards = select_cards(deck, status, include_overrides=include_overrides)
        extension = {"csv": "csv", "md": "md", "json": "json"}[format_name]
        return {
            "deck_id": deck["deck_id"],
            "filename": f"{deck['deck_id']}-{status}.{extension}",
            "media_type": EXPORT_MEDIA_TYPES[format_name],
            "content": content,
            "card_count": len(cards),
            "status": status,
            "include_overrides": include_overrides,
            "quality_status": deck["quality_status"],
            "review_summary": deck["review_summary"],
        }

    def failures(self, limit: int = 20) -> list[dict]:
        return self.store.read_failures(limit=limit)

    def counts(self) -> dict:
        failures = 0
        if self.store.failure_log.exists():
            try:
                failures = sum(
                    1
                    for line in self.store.failure_log.read_text(
                        encoding="utf-8"
                    ).splitlines()
                    if line.strip()
                )
            except OSError:
                failures = 0
        return {
            "saved_decks": self.store.count_decks(),
            "failures_logged": failures,
        }

    def summary(self, deck: dict) -> dict:
        return deck_summary(deck)


def build_service(
    *,
    store_root: str | Path | None = None,
    config_path: str | Path | None = None,
    lessons_dir: str | Path | None = None,
) -> StudyService:
    config = load_config(config_path or PROJECT_ROOT / "config.json")
    store = DeckStore(store_root) if store_root else DeckStore.from_config(config)
    return StudyService(config, store, lessons_dir=lessons_dir)


def _require_deck_id(deck_id: str) -> str:
    if not isinstance(deck_id, str) or not DECK_ID_RE.match(deck_id):
        raise StorageError("Unknown saved deck.", field="deck")
    return deck_id


def _source_for_format(source: object, format_name: str) -> str:
    if not isinstance(source, str) or not source.strip():
        source = "pasted-lesson"
    name = Path(source.strip()).name or "pasted-lesson"
    extension = ".json" if format_name == "json" else ".txt"
    if Path(name).suffix.casefold() == extension:
        return name
    stem = Path(name).stem or "pasted-lesson"
    return f"{stem}{extension}"


def _public_lesson(path: Path, lesson: dict) -> dict:
    return {
        "id": path.stem,
        "filename": path.name,
        "title": lesson["title"],
        "subject": lesson["subject"],
        "page_count": lesson["page_count"],
        "characters": lesson["characters"],
        "words": lesson["word_count"],
        "preview": _preview(lesson["pages"][0]["text"]),
        "format": "json" if path.suffix.casefold() == ".json" else "text",
    }


def _preview(text: str) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    return compact[:180]
