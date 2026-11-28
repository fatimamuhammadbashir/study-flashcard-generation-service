"""Shared test fixtures."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from src.config import load_config
from src.deck import build_deck
from src.generator import generate_candidates
from src.lesson_input import load_lesson_file
from src.storage import DeckStore

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LESSONS = PROJECT_ROOT / "data" / "lessons"
FIXED_NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


class TempProjectCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.config = load_config()
        self.store = DeckStore(self.tmp / "var")

    def tearDown(self) -> None:
        self._temp.cleanup()

    def make_deck(
        self,
        lesson_name: str = "photosynthesis.json",
        *,
        deck_id: str = "DECK-TEST-001",
        now: datetime | None = FIXED_NOW,
    ) -> dict:
        lesson = load_lesson_file(LESSONS / lesson_name, self.config)
        candidates = generate_candidates(lesson, self.config)
        return build_deck(
            lesson,
            candidates,
            self.config,
            deck_id=deck_id,
            now=now,
        )

    def save_deck(self, deck: dict, name: str = "deck.json") -> Path:
        return self.store.save_deck(deck, self.tmp / name)

    def write_lesson(self, name: str, content: str | dict) -> Path:
        path = self.tmp / name
        if isinstance(content, str):
            path.write_text(content, encoding="utf-8")
        else:
            path.write_text(json.dumps(content), encoding="utf-8")
        return path

    def lesson_json(self, text: str, *, title: str = "Test Lesson") -> dict:
        return {
            "title": title,
            "subject": "General",
            "pages": [{"page": 1, "text": text}],
        }
