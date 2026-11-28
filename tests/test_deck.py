from __future__ import annotations

import unittest
from datetime import datetime, timezone

from src.deck import build_deck, make_deck_id, refresh_deck_state, utc_timestamp
from src.lesson_input import load_lesson_file

from tests.helpers import FIXED_NOW, LESSONS, TempProjectCase


class DeckTests(TempProjectCase):
    def test_photosynthesis_deck_is_fully_grounded(self) -> None:
        deck = self.make_deck()
        self.assertEqual(deck["deck_id"], "DECK-TEST-001")
        self.assertEqual(deck["summary"]["accepted_count"], 9)
        self.assertEqual(deck["summary"]["rejected_count"], 0)
        self.assertEqual(deck["summary"]["duplicate_count"], 0)
        self.assertEqual(deck["summary"]["pages_covered"], [1, 2, 3])
        self.assertEqual(deck["quality_status"], "pass")
        self.assertTrue(deck["quality_checks"]["all_answers_grounded"])
        self.assertEqual(deck["review_summary"], {
            "pending": 9,
            "approved": 0,
            "rejected": 0,
            "overrides": 0,
        })
        for index, card in enumerate(deck["cards"], start=1):
            self.assertEqual(card["card_id"], f"FC-{index:03d}")
            self.assertEqual(card["status"], "pending")
            self.assertFalse(card["override"])
            self.assertEqual(card["revision"], 0)
            self.assertTrue(card["grounding"]["grounded"])
        self.assertEqual(deck["created_at"], "2026-01-01T12:00:00Z")
        self.assertEqual(deck["lesson"]["pages"][0]["page"], 1)
        self.assertIn("Photosynthesis", deck["lesson"]["full_text"])

    def test_custom_candidates_are_rejected_or_deduplicated(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        valid = {
            "candidate_id": "CAND-001",
            "question": "What is photosynthesis?",
            "answer": "the process by which green plants make food using sunlight",
            "page": 1,
            "source_excerpt": (
                "Photosynthesis is the process by which green plants make food "
                "using sunlight."
            ),
            "rule": "definition",
            "term": "Photosynthesis",
        }
        unsupported = {
            **valid,
            "candidate_id": "CAND-002",
            "question": "Where does photosynthesis happen?",
            "answer": "inside the moon",
            "source_excerpt": "Photosynthesis happens inside the moon.",
        }
        duplicate = {
            **valid,
            "candidate_id": "CAND-003",
        }
        deck = build_deck(
            lesson,
            [valid, unsupported, duplicate],
            self.config,
            deck_id="DECK-CUSTOM-001",
            now=FIXED_NOW,
        )
        self.assertEqual(deck["summary"]["accepted_count"], 1)
        self.assertEqual(deck["summary"]["rejected_count"], 1)
        self.assertEqual(deck["summary"]["duplicate_count"], 1)
        self.assertEqual(deck["cards"][0]["card_id"], "FC-001")
        self.assertEqual(deck["rejected_candidates"][0]["candidate_id"], "CAND-002")
        self.assertIn(
            "Answer is not grounded in the supplied lesson.",
            deck["rejected_candidates"][0]["reasons"],
        )
        self.assertEqual(deck["duplicates"][0]["candidate_id"], "CAND-003")
        self.assertEqual(deck["duplicates"][0]["duplicate_of"], "FC-001")
        self.assertEqual(deck["duplicates"][0]["similarity"], 1.0)

    def test_empty_candidate_list_needs_attention(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        deck = build_deck(lesson, [], self.config, deck_id="DECK-EMPTY-001", now=FIXED_NOW)
        self.assertEqual(deck["cards"], [])
        self.assertEqual(deck["quality_status"], "needs_attention")
        self.assertFalse(deck["quality_checks"]["has_cards"])

    def test_refresh_deck_state_updates_review_counts_and_quality(self) -> None:
        deck = self.make_deck()
        deck["cards"][0]["status"] = "approved"
        deck["cards"][1]["status"] = "rejected"
        deck["cards"][2]["override"] = True
        deck["cards"][2]["grounding"] = {"grounded": False, "checks": [], "reasons": []}
        refresh_deck_state(deck)
        self.assertEqual(deck["review_summary"], {
            "pending": 7,
            "approved": 1,
            "rejected": 1,
            "overrides": 1,
        })
        self.assertFalse(deck["quality_checks"]["all_answers_grounded"])
        self.assertTrue(deck["quality_checks"]["all_approved_cards_grounded"])
        self.assertEqual(deck["quality_status"], "needs_attention")

    def test_make_deck_id_uses_timestamp_and_suffix(self) -> None:
        deck_id = make_deck_id(FIXED_NOW)
        self.assertTrue(deck_id.startswith("DECK-20260101-120000-"))
        self.assertEqual(len(deck_id.split("-")[-1]), 6)

    def test_utc_timestamp_handles_naive_and_aware_datetimes(self) -> None:
        naive = datetime(2026, 1, 1, 12, 0)
        self.assertEqual(utc_timestamp(naive), "2026-01-01T12:00:00Z")
        aware = datetime(2026, 1, 1, 13, 0, tzinfo=timezone.utc)
        self.assertEqual(utc_timestamp(aware), "2026-01-01T13:00:00Z")
