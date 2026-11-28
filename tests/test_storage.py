from __future__ import annotations

import copy
import csv
import json
import unittest

from src.config import PROJECT_ROOT
from src.errors import ExportError, StorageError
from src.review import approve_card, edit_card, reject_card
from src.storage import DeckStore, select_cards, validate_deck

from tests.helpers import FIXED_NOW, TempProjectCase


class StorageTests(TempProjectCase):
    def test_save_and_load_roundtrip(self) -> None:
        deck = self.make_deck()
        path = self.save_deck(deck)
        self.assertTrue(path.exists())
        loaded = self.store.load_deck(path)
        self.assertEqual(loaded, deck)
        self.assertEqual(loaded["deck_id"], "DECK-TEST-001")

    def test_save_rejects_invalid_deck_id(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["deck_id"] = "bad id!"
        with self.assertRaises(StorageError):
            self.save_deck(deck)

    def test_save_leaves_no_temporary_file(self) -> None:
        path = self.save_deck(self.make_deck())
        leftovers = list(path.parent.glob(".*.tmp"))
        self.assertEqual(leftovers, [])

    def test_load_missing_deck_is_rejected(self) -> None:
        with self.assertRaises(StorageError) as caught:
            self.store.load_deck(self.tmp / "missing.json")
        self.assertIn("not found", caught.exception.message)

    def test_load_malformed_json_is_rejected(self) -> None:
        path = self.tmp / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(StorageError) as caught:
            self.store.load_deck(path)
        self.assertIn("not valid JSON", caught.exception.message)

    def test_load_non_object_json_is_rejected(self) -> None:
        path = self.tmp / "list.json"
        path.write_text("[]", encoding="utf-8")
        with self.assertRaises(StorageError):
            self.store.load_deck(path)

    def test_validate_deck_requires_core_sections(self) -> None:
        deck = self.make_deck()
        for key in ("deck_id", "lesson", "cards", "summary", "review_summary"):
            broken = copy.deepcopy(deck)
            del broken[key]
            with self.subTest(key=key):
                with self.assertRaises(StorageError):
                    validate_deck(broken)

    def test_validate_deck_rejects_duplicate_lesson_pages(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["lesson"]["pages"].append(copy.deepcopy(deck["lesson"]["pages"][0]))
        with self.assertRaises(StorageError) as caught:
            validate_deck(deck)
        self.assertIn("Duplicate deck lesson page", caught.exception.message)

    def test_validate_deck_rejects_card_page_not_in_lesson(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["cards"][0]["page"] = 99
        with self.assertRaises(StorageError):
            validate_deck(deck)

    def test_validate_deck_rejects_duplicate_card_ids(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["cards"][1]["card_id"] = deck["cards"][0]["card_id"]
        with self.assertRaises(StorageError):
            validate_deck(deck)

    def test_validate_deck_rejects_invalid_status_and_grounding(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["cards"][0]["status"] = "maybe"
        with self.assertRaises(StorageError):
            validate_deck(deck)

        deck = copy.deepcopy(self.make_deck())
        deck["cards"][0]["grounding"] = {}
        with self.assertRaises(StorageError):
            validate_deck(deck)

    def test_validate_deck_rejects_empty_card_fields(self) -> None:
        deck = copy.deepcopy(self.make_deck())
        deck["cards"][0]["question"] = " "
        with self.assertRaises(StorageError):
            validate_deck(deck)

    def test_log_generation_failures_does_not_log_lesson_text(self) -> None:
        deck = self.make_deck("grounding_edge_cases.txt", deck_id="DECK-EDGE-001")
        self.save_deck(deck)
        self.store.log_generation_failures(deck)
        records = self.store.read_failures()
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "generation_rejected")
        self.assertEqual(records[0]["candidate_id"], "CAND-002")
        self.assertIn("pronoun", records[0]["reasons"][0])
        log_text = self.store.failure_log.read_text(encoding="utf-8")
        self.assertNotIn("thin layer", log_text)
        self.assertNotIn("A cell membrane", log_text)
        self.assertNotIn("full_text", log_text)

    def test_duplicate_failures_are_logged_without_card_text(self) -> None:
        deck = self.make_deck("repeated_practice.txt", deck_id="DECK-REPEAT-001")
        self.save_deck(deck)
        self.store.log_generation_failures(deck)
        records = self.store.read_failures()
        self.assertEqual(len(records), 2)
        self.assertTrue(all(record["event"] == "duplicate" for record in records))
        self.assertEqual(records[0]["duplicate_of"], "FC-001")
        self.assertEqual(records[0]["similarity"], 1.0)
        log_text = self.store.failure_log.read_text(encoding="utf-8")
        self.assertNotIn("Evaporation", log_text)

    def test_unsupported_edit_is_logged_with_override_flag(self) -> None:
        deck = self.make_deck()
        self.save_deck(deck)
        self.store.log_unsupported_edit(
            deck,
            "FC-001",
            ["Answer is not grounded in the supplied lesson."],
            "Ms. Rahman",
            overridden=False,
        )
        self.store.log_unsupported_edit(
            deck,
            "FC-001",
            ["Answer is not grounded in the supplied lesson."],
            "Ms. Rahman",
            overridden=True,
        )
        records = self.store.read_failures()
        self.assertEqual([record["overridden"] for record in records], [False, True])
        self.assertTrue(all(record["event"] == "unsupported_edit" for record in records))

    def test_read_failures_limit_and_invalid_limit(self) -> None:
        deck = self.make_deck()
        for index in range(3):
            self.store.log_unsupported_edit(
                deck,
                f"FC-00{index + 1}",
                ["Reason."],
                "teacher",
                overridden=False,
            )
        self.assertEqual(len(self.store.read_failures(limit=2)), 2)
        with self.assertRaises(StorageError):
            self.store.read_failures(limit=0)
        with self.assertRaises(StorageError):
            self.store.read_failures(limit=True)  # type: ignore[arg-type]

    def test_read_failures_skips_malformed_lines(self) -> None:
        self.store.failure_log.parent.mkdir(parents=True, exist_ok=True)
        self.store.failure_log.write_text(
            'not json\n{"event": "duplicate", "deck_id": "DECK-1"}\n',
            encoding="utf-8",
        )
        records = self.store.read_failures()
        self.assertEqual(records, [{"event": "duplicate", "deck_id": "DECK-1"}])

    def test_read_failures_returns_empty_when_log_missing(self) -> None:
        self.assertEqual(self.store.read_failures(), [])

    def test_export_csv_contains_approved_cards_only(self) -> None:
        deck = self.make_deck()
        approve_card(deck, "FC-001", now=FIXED_NOW)
        approve_card(deck, "FC-002", now=FIXED_NOW)
        path = self.tmp / "exports" / "approved.csv"
        self.store.export_deck(deck, format_name="csv", path=path)
        self.assertTrue(path.exists())
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["card_id"], "FC-001")
        self.assertEqual(rows[0]["status"], "approved")
        self.assertEqual(rows[0]["override"], "False")
        self.assertEqual(rows[0]["page"], "1")
        self.assertTrue(rows[0]["source_excerpt"])

    def test_export_markdown_contains_questions_and_sources(self) -> None:
        deck = self.make_deck()
        approve_card(deck, "FC-001", now=FIXED_NOW)
        path = self.tmp / "approved.md"
        self.store.export_deck(deck, format_name="md", path=path)
        text = path.read_text(encoding="utf-8")
        self.assertIn("# Flashcards: Photosynthesis", text)
        self.assertIn("## FC-001 - Page 1", text)
        self.assertIn("**Q:** What is photosynthesis?", text)
        self.assertIn("**A:** the process by which green plants make food using sunlight", text)
        self.assertIn("> Source: Photosynthesis is the process", text)
        self.assertIn("Overrides included: no", text)

    def test_export_json_contains_export_metadata(self) -> None:
        deck = self.make_deck()
        approve_card(deck, "FC-001", now=FIXED_NOW)
        path = self.tmp / "approved.json"
        self.store.export_deck(deck, format_name="json", path=path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["deck_id"], "DECK-TEST-001")
        self.assertEqual(payload["export"]["status"], "approved")
        self.assertEqual(payload["export"]["card_count"], 1)
        self.assertEqual(len(payload["cards"]), 1)
        self.assertIn("pages", payload["lesson"])

    def test_export_pending_and_rejected_statuses(self) -> None:
        deck = self.make_deck()
        reject_card(deck, "FC-001", now=FIXED_NOW)
        path = self.tmp / "rejected.csv"
        self.store.export_deck(deck, format_name="csv", path=path, status="rejected")
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["card_id"], "FC-001")

        pending_path = self.tmp / "pending.csv"
        self.store.export_deck(deck, format_name="csv", path=pending_path, status="pending")
        with pending_path.open(encoding="utf-8", newline="") as handle:
            pending_rows = list(csv.DictReader(handle))
        self.assertEqual(len(pending_rows), 8)

    def test_export_with_no_matching_cards_is_rejected(self) -> None:
        deck = self.make_deck()
        with self.assertRaises(ExportError):
            self.store.export_deck(
                deck,
                format_name="csv",
                path=self.tmp / "none.csv",
                status="approved",
            )

    def test_export_rejects_invalid_format_and_status(self) -> None:
        deck = self.make_deck()
        with self.assertRaises(ExportError):
            self.store.export_deck(
                deck,
                format_name="xlsx",
                path=self.tmp / "x.xlsx",
            )
        with self.assertRaises(ExportError):
            self.store.export_deck(
                deck,
                format_name="csv",
                path=self.tmp / "x.csv",
                status="maybe",
            )

    def test_override_is_excluded_by_default_and_flagged_when_included(self) -> None:
        deck = self.make_deck()
        edit_card(
            deck,
            "FC-001",
            question="What is photosynthesis?",
            answer="the process that happens inside the moon",
            config=self.config,
            allow_unsupported=True,
            now=FIXED_NOW,
        )
        approve_card(deck, "FC-001", now=FIXED_NOW)
        approve_card(deck, "FC-002", now=FIXED_NOW)

        default_path = self.tmp / "default.csv"
        self.store.export_deck(deck, format_name="csv", path=default_path)
        with default_path.open(encoding="utf-8", newline="") as handle:
            default_rows = list(csv.DictReader(handle))
        self.assertEqual([row["card_id"] for row in default_rows], ["FC-002"])

        override_path = self.tmp / "override.csv"
        self.store.export_deck(
            deck,
            format_name="csv",
            path=override_path,
            include_overrides=True,
        )
        with override_path.open(encoding="utf-8", newline="") as handle:
            override_rows = list(csv.DictReader(handle))
        self.assertEqual([row["card_id"] for row in override_rows], ["FC-001", "FC-002"])
        self.assertEqual(override_rows[0]["override"], "True")

    def test_select_cards_never_exports_ungrounded_without_override(self) -> None:
        deck = self.make_deck()
        deck["cards"][0]["status"] = "approved"
        deck["cards"][0]["grounding"] = {"grounded": False, "checks": [], "reasons": []}
        deck["cards"][0]["override"] = False
        self.assertEqual(select_cards(deck, "approved"), [])
        self.assertEqual(select_cards(deck, "approved", include_overrides=True), [])

    def test_from_config_resolves_project_relative_paths(self) -> None:
        store = DeckStore.from_config(self.config)
        self.assertEqual(store.decks_dir, PROJECT_ROOT / "var" / "decks")
        self.assertEqual(
            store.failure_log,
            PROJECT_ROOT / "var" / "logs" / "failures.jsonl",
        )
