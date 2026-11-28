from __future__ import annotations

import copy
import unittest

from src.errors import GroundingError, ReviewError
from src.review import approve_card, edit_card, find_card, reject_card

from tests.helpers import FIXED_NOW, TempProjectCase


class ReviewTests(TempProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.deck = self.make_deck()
        self.path = self.save_deck(self.deck)

    def test_approve_card_records_history_and_summary(self) -> None:
        card = approve_card(
            self.deck,
            "FC-001",
            actor="Ms. Rahman",
            note="Clear definition.",
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "approved")
        self.assertEqual(card["reviewed_by"], "Ms. Rahman")
        self.assertEqual(card["review_history"][-1]["action"], "approve")
        self.assertEqual(card["review_history"][-1]["note"], "Clear definition.")
        self.assertEqual(self.deck["review_summary"]["approved"], 1)
        self.assertEqual(self.deck["review_history"][-1]["card_id"], "FC-001")
        self.assertEqual(self.deck["updated_at"], "2026-01-01T12:00:00Z")

    def test_reject_card_records_history(self) -> None:
        card = reject_card(
            self.deck,
            "FC-002",
            actor="Ms. Rahman",
            note="Too easy for this class.",
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "rejected")
        self.assertEqual(self.deck["review_summary"]["rejected"], 1)
        self.assertEqual(card["review_history"][-1]["action"], "reject")

    def test_grounded_edit_resets_status_and_increments_revision(self) -> None:
        card = edit_card(
            self.deck,
            "FC-001",
            question="What is the definition of photosynthesis?",
            answer="the process by which green plants make food using sunlight",
            config=self.config,
            actor="Ms. Rahman",
            note="Clarified wording.",
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "pending")
        self.assertEqual(card["revision"], 1)
        self.assertTrue(card["grounding"]["grounded"])
        self.assertFalse(card["override"])
        self.assertEqual(card["edited_by"], "Ms. Rahman")
        self.assertEqual(
            card["review_history"][-1]["changes"]["question"]["to"],
            "What is the definition of photosynthesis?",
        )

    def test_unsupported_edit_is_rejected_without_changing_card(self) -> None:
        original_question = self.deck["cards"][0]["question"]
        original_answer = self.deck["cards"][0]["answer"]
        with self.assertRaises(GroundingError) as caught:
            edit_card(
                self.deck,
                "FC-001",
                question=original_question,
                answer="the process that happens inside the moon",
                config=self.config,
            )
        self.assertIn("not grounded", caught.exception.message)
        self.assertEqual(self.deck["cards"][0]["question"], original_question)
        self.assertEqual(self.deck["cards"][0]["answer"], original_answer)
        self.assertEqual(self.deck["cards"][0]["revision"], 0)

    def test_unsupported_edit_can_be_overridden_and_flagged(self) -> None:
        card = edit_card(
            self.deck,
            "FC-001",
            question="What is photosynthesis?",
            answer="the process that happens inside the moon",
            config=self.config,
            actor="Ms. Rahman",
            note="Teacher override demo.",
            allow_unsupported=True,
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "pending")
        self.assertTrue(card["override"])
        self.assertFalse(card["grounding"]["grounded"])
        self.assertEqual(card["override_by"], "Ms. Rahman")
        self.assertTrue(card["override_reasons"])
        self.assertEqual(self.deck["review_summary"]["overrides"], 1)

    def test_override_card_can_be_approved_but_quality_needs_attention(self) -> None:
        edit_card(
            self.deck,
            "FC-001",
            question="What is photosynthesis?",
            answer="the process that happens inside the moon",
            config=self.config,
            allow_unsupported=True,
            now=FIXED_NOW,
        )
        card = approve_card(self.deck, "FC-001", now=FIXED_NOW)
        self.assertEqual(card["status"], "approved")
        self.assertTrue(card["override"])
        self.assertFalse(card["grounding"]["grounded"])
        self.assertEqual(self.deck["quality_status"], "needs_attention")
        self.assertFalse(self.deck["quality_checks"]["all_approved_cards_grounded"])

    def test_ungrounded_card_without_override_cannot_be_approved(self) -> None:
        self.deck["cards"][0]["grounding"] = {
            "grounded": False,
            "checks": [],
            "reasons": ["Unsupported answer."],
        }
        with self.assertRaises(ReviewError) as caught:
            approve_card(self.deck, "FC-001")
        self.assertIn("failed grounding", caught.exception.message)

    def test_cannot_approve_twice(self) -> None:
        approve_card(self.deck, "FC-001")
        with self.assertRaises(ReviewError) as caught:
            approve_card(self.deck, "FC-001")
        self.assertIn("already approved", caught.exception.message)

    def test_cannot_reject_twice(self) -> None:
        reject_card(self.deck, "FC-001")
        with self.assertRaises(ReviewError) as caught:
            reject_card(self.deck, "FC-001")
        self.assertIn("already rejected", caught.exception.message)

    def test_unknown_card_is_rejected(self) -> None:
        with self.assertRaises(ReviewError) as caught:
            find_card(self.deck, "FC-999")
        self.assertIn("Card not found", caught.exception.message)

    def test_actor_is_required_and_bounded(self) -> None:
        with self.assertRaises(ReviewError):
            approve_card(self.deck, "FC-001", actor=" ")
        with self.assertRaises(ReviewError):
            approve_card(self.deck, "FC-001", actor="x" * 81)

    def test_note_must_be_bounded_text(self) -> None:
        with self.assertRaises(ReviewError):
            approve_card(self.deck, "FC-001", note="x" * 501)
        with self.assertRaises(ReviewError):
            approve_card(self.deck, "FC-001", note=42)  # type: ignore[arg-type]

    def test_edit_requires_question_and_answer(self) -> None:
        with self.assertRaises(ReviewError):
            edit_card(
                self.deck,
                "FC-001",
                question=" ",
                answer="the process by which green plants make food using sunlight",
                config=self.config,
            )
        with self.assertRaises(ReviewError):
            edit_card(
                self.deck,
                "FC-001",
                question="What is photosynthesis?",
                answer=" ",
                config=self.config,
            )

    def test_edit_answer_is_bounded_by_config(self) -> None:
        config = copy.deepcopy(self.config)
        config["generation"]["max_answer_characters"] = 10
        with self.assertRaises(ReviewError):
            edit_card(
                self.deck,
                "FC-001",
                question="What is photosynthesis?",
                answer="a long answer that exceeds the limit",
                config=config,
            )

    def test_editing_an_approved_card_clears_stale_review_metadata(self) -> None:
        approve_card(self.deck, "FC-001", now=FIXED_NOW)
        card = edit_card(
            self.deck,
            "FC-001",
            question="What is photosynthesis?",
            answer="the process by which green plants make food using sunlight",
            config=self.config,
            now=FIXED_NOW,
        )
        self.assertNotIn("reviewed_by", card)
        self.assertNotIn("reviewed_at", card)

    def test_editing_a_rejected_card_returns_it_to_pending(self) -> None:
        reject_card(self.deck, "FC-001")
        card = edit_card(
            self.deck,
            "FC-001",
            question="What is photosynthesis?",
            answer="the process by which green plants make food using sunlight",
            config=self.config,
        )
        self.assertEqual(card["status"], "pending")
        self.assertEqual(self.deck["review_summary"]["rejected"], 0)
        self.assertEqual(self.deck["review_summary"]["pending"], 9)
