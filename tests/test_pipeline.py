from __future__ import annotations

import copy
import json
import unittest

from src.errors import ExportError, GroundingError, ReviewError, ValidationError
from src.pipeline import export_deck, generate_deck, refresh_grounding, review_deck

from tests.helpers import FIXED_NOW, LESSONS, TempProjectCase


class PipelineTests(TempProjectCase):
    def test_generate_saves_deck_and_returns_summary(self) -> None:
        deck, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-001",
            now=FIXED_NOW,
        )
        self.assertTrue(path.exists())
        self.assertEqual(deck["deck_id"], "DECK-PIPE-001")
        self.assertEqual(deck["summary"]["accepted_count"], 9)
        loaded = self.store.load_deck(path)
        self.assertEqual(loaded["cards"][0]["question"], "What is photosynthesis?")
        self.assertFalse(self.store.failure_log.exists())

    def test_generate_logs_rejected_candidates(self) -> None:
        deck, _ = generate_deck(
            LESSONS / "grounding_edge_cases.txt",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-EDGE",
            now=FIXED_NOW,
        )
        self.assertEqual(deck["summary"]["rejected_count"], 1)
        records = self.store.read_failures()
        self.assertEqual(records[0]["event"], "generation_rejected")
        self.assertEqual(records[0]["candidate_id"], "CAND-002")

    def test_generate_logs_duplicates(self) -> None:
        deck, _ = generate_deck(
            LESSONS / "repeated_practice.txt",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-REPEAT",
            now=FIXED_NOW,
        )
        self.assertEqual(deck["summary"]["duplicate_count"], 2)
        records = self.store.read_failures()
        self.assertEqual(len(records), 2)
        self.assertTrue(all(record["event"] == "duplicate" for record in records))

    def test_generate_uses_explicit_deck_path(self) -> None:
        target = self.tmp / "custom" / "deck.json"
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_path=target,
            deck_id="DECK-PIPE-002",
            now=FIXED_NOW,
        )
        self.assertEqual(path, target)
        self.assertTrue(target.exists())

    def test_generate_respects_max_cards(self) -> None:
        config = copy.deepcopy(self.config)
        config["generation"]["max_cards"] = 2
        deck, _ = generate_deck(
            LESSONS / "photosynthesis.json",
            config=config,
            store=self.store,
            deck_id="DECK-PIPE-003",
            now=FIXED_NOW,
        )
        self.assertEqual(len(deck["cards"]), 2)

    def test_generate_with_no_candidates_saves_needs_attention_deck(self) -> None:
        path = self.write_lesson(
            "short_sentences.txt",
            "Cells are small. Cells grow. Cells divide. Cells adapt. "
            "Cells respond. Cells repair. Cells communicate. Cells specialise. "
            "Cells are alive. Cells need energy. Cells make proteins. Cells copy DNA.",
        )
        deck, _ = generate_deck(
            path,
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-EMPTY",
            now=FIXED_NOW,
        )
        self.assertEqual(deck["cards"], [])
        self.assertEqual(deck["quality_status"], "needs_attention")

    def test_generate_invalid_lesson_raises(self) -> None:
        with self.assertRaises(ValidationError):
            generate_deck(
                self.tmp / "missing.json",
                config=self.config,
                store=self.store,
            )

    def test_review_approve_persists(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-004",
            now=FIXED_NOW,
        )
        deck, card = review_deck(
            path,
            action="approve",
            card_id="FC-001",
            actor="Ms. Rahman",
            note="Good.",
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "approved")
        loaded = self.store.load_deck(path)
        self.assertEqual(loaded["cards"][0]["status"], "approved")
        self.assertEqual(loaded["review_summary"]["approved"], 1)
        self.assertEqual(deck["review_history"][0]["card_id"], "FC-001")

    def test_review_grounded_edit_persists(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-005",
            now=FIXED_NOW,
        )
        _, card = review_deck(
            path,
            action="edit",
            card_id="FC-001",
            question="What is the definition of photosynthesis?",
            answer="the process by which green plants make food using sunlight",
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        self.assertEqual(card["status"], "pending")
        self.assertEqual(card["revision"], 1)
        loaded = self.store.load_deck(path)
        self.assertEqual(loaded["cards"][0]["question"], "What is the definition of photosynthesis?")

    def test_review_unsupported_edit_logs_and_does_not_persist(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-006",
            now=FIXED_NOW,
        )
        with self.assertRaises(GroundingError):
            review_deck(
                path,
                action="edit",
                card_id="FC-001",
                question="What is photosynthesis?",
                answer="the process that happens inside the moon",
                config=self.config,
                store=self.store,
            )
        loaded = self.store.load_deck(path)
        self.assertEqual(loaded["cards"][0]["answer"], "the process by which green plants make food using sunlight")
        records = self.store.read_failures()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "unsupported_edit")
        self.assertFalse(records[0]["overridden"])

    def test_review_override_logs_and_persists(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-007",
            now=FIXED_NOW,
        )
        _, card = review_deck(
            path,
            action="edit",
            card_id="FC-001",
            question="What is photosynthesis?",
            answer="the process that happens inside the moon",
            allow_unsupported=True,
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        self.assertTrue(card["override"])
        loaded = self.store.load_deck(path)
        self.assertTrue(loaded["cards"][0]["override"])
        records = self.store.read_failures()
        self.assertEqual(records[0]["event"], "unsupported_edit")
        self.assertTrue(records[0]["overridden"])

    def test_review_edit_requires_question_and_answer(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-008",
            now=FIXED_NOW,
        )
        with self.assertRaises(ReviewError):
            review_deck(
                path,
                action="edit",
                card_id="FC-001",
                question="What is photosynthesis?",
                config=self.config,
                store=self.store,
            )

    def test_review_unknown_action_is_rejected(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-009",
            now=FIXED_NOW,
        )
        with self.assertRaises(ReviewError):
            review_deck(
                path,
                action="publish",
                card_id="FC-001",
                config=self.config,
                store=self.store,
            )

    def test_export_approved_cards(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-010",
            now=FIXED_NOW,
        )
        for card_id in ("FC-001", "FC-002"):
            review_deck(
                path,
                action="approve",
                card_id=card_id,
                config=self.config,
                store=self.store,
                now=FIXED_NOW,
            )
        out = self.tmp / "exports" / "approved.csv"
        exported, deck, count = export_deck(
            path,
            format_name="csv",
            out_path=out,
            config=self.config,
            store=self.store,
        )
        self.assertEqual(exported, out)
        self.assertEqual(count, 2)
        self.assertTrue(out.exists())
        self.assertEqual(deck["review_summary"]["approved"], 2)

    def test_export_without_approved_cards_is_rejected(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-011",
            now=FIXED_NOW,
        )
        with self.assertRaises(ExportError):
            export_deck(
                path,
                format_name="csv",
                out_path=self.tmp / "none.csv",
                config=self.config,
                store=self.store,
            )

    def test_export_revalidates_tampered_deck(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-012",
            now=FIXED_NOW,
        )
        review_deck(
            path,
            action="approve",
            card_id="FC-001",
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        deck = self.store.load_deck(path)
        deck["cards"][0]["answer"] = "the process that happens inside the moon"
        self.store.save_deck(deck, path)
        with self.assertRaises(ExportError):
            export_deck(
                path,
                format_name="csv",
                out_path=self.tmp / "tampered.csv",
                config=self.config,
                store=self.store,
            )

    def test_export_include_overrides(self) -> None:
        _, path = generate_deck(
            LESSONS / "photosynthesis.json",
            config=self.config,
            store=self.store,
            deck_id="DECK-PIPE-013",
            now=FIXED_NOW,
        )
        review_deck(
            path,
            action="edit",
            card_id="FC-001",
            question="What is photosynthesis?",
            answer="the process that happens inside the moon",
            allow_unsupported=True,
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        review_deck(
            path,
            action="approve",
            card_id="FC-001",
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        review_deck(
            path,
            action="approve",
            card_id="FC-002",
            config=self.config,
            store=self.store,
            now=FIXED_NOW,
        )
        _, _, default_count = export_deck(
            path,
            format_name="json",
            out_path=self.tmp / "default.json",
            config=self.config,
            store=self.store,
        )
        _, _, override_count = export_deck(
            path,
            format_name="json",
            out_path=self.tmp / "override.json",
            include_overrides=True,
            config=self.config,
            store=self.store,
        )
        self.assertEqual(default_count, 1)
        self.assertEqual(override_count, 2)
        payload = json.loads((self.tmp / "override.json").read_text(encoding="utf-8"))
        self.assertEqual(payload["export"]["include_overrides"], True)
        self.assertTrue(any(card["override"] for card in payload["cards"]))

    def test_refresh_grounding_updates_flags(self) -> None:
        deck = self.make_deck()
        deck["cards"][0]["answer"] = "the process that happens inside the moon"
        refresh_grounding(deck, self.config)
        self.assertFalse(deck["cards"][0]["grounding"]["grounded"])
        self.assertEqual(deck["quality_status"], "needs_attention")
