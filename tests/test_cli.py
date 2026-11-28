from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from src.cli import main

from tests.helpers import LESSONS, TempProjectCase


class CliTests(TempProjectCase):
    def run_cli(self, *args: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(args))
        return code, stdout.getvalue(), stderr.getvalue()

    def generate(self, lesson: Path, deck_id: str = "DECK-CLI-001") -> Path:
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "generate",
            str(lesson),
            "--root",
            root,
            "--deck-id",
            deck_id,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        return Path(payload["deck_path"])

    def test_generate_json(self) -> None:
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "generate",
            str(LESSONS / "photosynthesis.json"),
            "--root",
            root,
            "--deck-id",
            "DECK-CLI-001",
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["deck_id"], "DECK-CLI-001")
        self.assertEqual(payload["summary"]["accepted_count"], 9)
        self.assertEqual(payload["quality_status"], "pass")
        self.assertTrue(Path(payload["deck_path"]).exists())
        self.assertEqual(len(payload["cards"]), 9)

    def test_generate_text_output(self) -> None:
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "generate",
            str(LESSONS / "photosynthesis.json"),
            "--root",
            root,
            "--deck-id",
            "DECK-CLI-TEXT",
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("Deck: DECK-CLI-TEXT", stdout)
        self.assertIn("Quality: pass", stdout)
        self.assertIn("Saved:", stdout)
        self.assertIn("FC-001 [pending]", stdout)

    def test_show_json_and_text(self) -> None:
        deck_path = self.generate(LESSONS / "photosynthesis.json")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "show", str(deck_path), "--root", root, "--json"
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["deck_id"], "DECK-CLI-001")
        self.assertEqual(payload["review_summary"]["pending"], 9)

        code, stdout, stderr = self.run_cli("show", str(deck_path), "--root", root)
        self.assertEqual(code, 0, stderr)
        self.assertIn("Review: pending=9", stdout)
        self.assertIn("Q: What is photosynthesis?", stdout)

    def test_review_approve_and_edit(self) -> None:
        deck_path = self.generate(LESSONS / "photosynthesis.json")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-001",
            "--action",
            "approve",
            "--actor",
            "Ms. Rahman",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["card"]["status"], "approved")
        self.assertEqual(payload["review_summary"]["approved"], 1)

        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-002",
            "--action",
            "edit",
            "--question",
            "What is chlorophyll?",
            "--answer",
            "the green pigment that absorbs light energy",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["card"]["status"], "pending")
        self.assertEqual(payload["card"]["revision"], 1)

    def test_review_unsupported_edit_returns_error_and_logs(self) -> None:
        deck_path = self.generate(LESSONS / "photosynthesis.json")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-001",
            "--action",
            "edit",
            "--question",
            "What is photosynthesis?",
            "--answer",
            "the process that happens inside the moon",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 2)
        payload = json.loads(stderr)
        self.assertEqual(payload["error"]["type"], "grounding_error")
        self.assertEqual(stdout, "")

        code, stdout, stderr = self.run_cli(
            "failures", "--root", root, "--json"
        )
        self.assertEqual(code, 0, stderr)
        failures = json.loads(stdout)
        self.assertEqual(failures["count"], 1)
        self.assertEqual(failures["records"][0]["event"], "unsupported_edit")
        self.assertFalse(failures["records"][0]["overridden"])

    def test_review_override_and_export(self) -> None:
        deck_path = self.generate(LESSONS / "photosynthesis.json")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-001",
            "--action",
            "edit",
            "--question",
            "What is photosynthesis?",
            "--answer",
            "the process that happens inside the moon",
            "--allow-unsupported",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertTrue(payload["card"]["override"])
        self.assertFalse(payload["card"]["grounding"]["grounded"])

        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-001",
            "--action",
            "approve",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)

        code, stdout, stderr = self.run_cli(
            "review",
            str(deck_path),
            "--card",
            "FC-002",
            "--action",
            "approve",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)

        out = self.tmp / "exports" / "approved.csv"
        code, stdout, stderr = self.run_cli(
            "export",
            str(deck_path),
            "--format",
            "csv",
            "--out",
            str(out),
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["card_count"], 1)
        self.assertTrue(out.exists())

        override_out = self.tmp / "exports" / "override.csv"
        code, stdout, stderr = self.run_cli(
            "export",
            str(deck_path),
            "--format",
            "csv",
            "--out",
            str(override_out),
            "--include-overrides",
            "--root",
            root,
            "--json",
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout)["card_count"], 2)

    def test_export_without_approved_cards_returns_error(self) -> None:
        deck_path = self.generate(LESSONS / "photosynthesis.json")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "export",
            str(deck_path),
            "--format",
            "csv",
            "--out",
            str(self.tmp / "none.csv"),
            "--root",
            root,
        )
        self.assertEqual(code, 2)
        self.assertIn("No grounded cards", stderr)

    def test_failures_json_from_rejection(self) -> None:
        self.generate(LESSONS / "grounding_edge_cases.txt", deck_id="DECK-CLI-EDGE")
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli("failures", "--root", root, "--json")
        self.assertEqual(code, 0, stderr)
        payload = json.loads(stdout)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["records"][0]["event"], "generation_rejected")

    def test_generate_missing_lesson_returns_error(self) -> None:
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "generate",
            str(self.tmp / "missing.json"),
            "--root",
            root,
        )
        self.assertEqual(code, 2)
        self.assertIn("validation_error", stderr)

    def test_show_missing_deck_returns_error(self) -> None:
        root = str(self.tmp / "runtime")
        code, stdout, stderr = self.run_cli(
            "show",
            str(self.tmp / "missing.json"),
            "--root",
            root,
        )
        self.assertEqual(code, 2)
        self.assertIn("storage_error", stderr)
