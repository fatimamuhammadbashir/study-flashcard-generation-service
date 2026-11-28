from __future__ import annotations

import copy
import unittest

from src.errors import ValidationError
from src.lesson_input import find_page, load_lesson_file

from tests.helpers import LESSONS, TempProjectCase


class LessonInputTests(TempProjectCase):
    def test_load_json_lesson_with_pages(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        self.assertEqual(lesson["title"], "Photosynthesis")
        self.assertEqual(lesson["subject"], "Science")
        self.assertEqual(lesson["page_count"], 3)
        self.assertEqual(lesson["source"], "photosynthesis.json")
        self.assertGreater(lesson["characters"], 100)
        self.assertGreater(lesson["word_count"], 20)
        self.assertIn("Chlorophyll", lesson["pages"][0]["text"])

    def test_load_page_marked_text_lesson(self) -> None:
        lesson = load_lesson_file(LESSONS / "ancient_egypt.txt", self.config)
        self.assertEqual(lesson["page_count"], 2)
        self.assertEqual(lesson["title"], "Ancient Egypt")
        self.assertIn("Battle of the Nile", lesson["pages"][1]["text"])
        self.assertNotIn("--- Page", lesson["full_text"])

    def test_load_bracket_page_markers(self) -> None:
        path = self.write_lesson(
            "cells.txt",
            "[Page 1]\n"
            "A cell membrane controls what enters and leaves the cell. "
            "The nucleus contains genetic material and controls the cell.\n",
        )
        lesson = load_lesson_file(path, self.config)
        self.assertEqual(lesson["page_count"], 1)
        self.assertEqual(lesson["pages"][0]["page"], 1)

    def test_text_without_markers_is_page_one(self) -> None:
        path = self.write_lesson(
            "plain_notes.txt",
            "The cell membrane controls what enters and leaves the cell. "
            "The nucleus contains genetic material and controls the cell. "
            "Mitochondria release energy from food during respiration.",
        )
        lesson = load_lesson_file(path, self.config)
        self.assertEqual(lesson["title"], "Plain Notes")
        self.assertEqual(lesson["page_count"], 1)
        self.assertEqual(lesson["pages"][0]["page"], 1)
        self.assertTrue(lesson["pages"][0]["text"].startswith("The cell membrane"))

    def test_bom_is_removed(self) -> None:
        path = self.tmp / "bom.txt"
        path.write_bytes(
            b"\xef\xbb\xbf"
            b"The cell membrane controls what enters and leaves the cell. "
            b"The nucleus contains genetic material and controls the cell. "
            b"Mitochondria release energy from food during respiration."
        )
        lesson = load_lesson_file(path, self.config)
        self.assertFalse(lesson["full_text"].startswith("\ufeff"))

    def test_missing_lesson_file_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            load_lesson_file(self.tmp / "missing.json", self.config)

    def test_directory_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            load_lesson_file(self.tmp, self.config)

    def test_unsupported_extension_is_rejected(self) -> None:
        path = self.tmp / "lesson.csv"
        path.write_text("a,b", encoding="utf-8")
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, self.config)
        self.assertIn("Unsupported lesson type", caught.exception.message)

    def test_invalid_utf8_is_rejected(self) -> None:
        path = self.tmp / "bad.txt"
        path.write_bytes(b"\xff\xfe\x00")
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, self.config)
        self.assertIn("UTF-8", caught.exception.message)

    def test_invalid_json_is_rejected(self) -> None:
        path = self.tmp / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, self.config)
        self.assertIn("not valid", caught.exception.message)

    def test_json_must_be_an_object(self) -> None:
        path = self.write_lesson("list.json", [])
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_json_requires_pages(self) -> None:
        path = self.write_lesson("empty.json", {"title": "Empty", "pages": []})
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_json_page_number_must_be_positive(self) -> None:
        path = self.write_lesson(
            "bad_page.json",
            {"title": "Bad", "pages": [{"page": 0, "text": "Some lesson text."}]},
        )
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_json_duplicate_page_numbers_are_rejected(self) -> None:
        path = self.write_lesson(
            "duplicate_page.json",
            {
                "title": "Duplicate",
                "pages": [
                    {"page": 1, "text": "A cell membrane controls the cell."},
                    {"page": 1, "text": "The nucleus contains genetic material."},
                ],
            },
        )
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, self.config)
        self.assertIn("Duplicate page", caught.exception.message)

    def test_json_page_text_must_be_a_string(self) -> None:
        path = self.write_lesson(
            "bad_text.json",
            {"title": "Bad", "pages": [{"page": 1, "text": 42}]},
        )
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_json_empty_page_text_is_rejected(self) -> None:
        path = self.write_lesson(
            "blank_page.json",
            {"title": "Blank", "pages": [{"page": 1, "text": "   "}]},
        )
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_json_title_and_subject_are_required(self) -> None:
        for field in ("title", "subject"):
            payload = self.lesson_json("A cell membrane controls what enters and leaves the cell.")
            payload[field] = " "
            path = self.write_lesson(f"bad_{field}.json", payload)
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    load_lesson_file(path, self.config)

    def test_lesson_too_short_is_rejected(self) -> None:
        path = self.write_lesson("short.json", self.lesson_json("Cells are small."))
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, self.config)
        self.assertIn("too short", caught.exception.message)

    def test_lesson_too_long_is_rejected(self) -> None:
        config = copy.deepcopy(self.config)
        config["input"]["min_characters"] = 10
        config["input"]["max_characters"] = 50
        path = self.write_lesson(
            "long.txt",
            "A cell membrane controls what enters and leaves the cell. "
            "The nucleus contains genetic material and controls the cell.",
        )
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(path, config)
        self.assertIn("too long", caught.exception.message)

    def test_too_many_pages_is_rejected(self) -> None:
        config = copy.deepcopy(self.config)
        config["input"]["max_pages"] = 1
        with self.assertRaises(ValidationError) as caught:
            load_lesson_file(LESSONS / "water_cycle.json", config)
        self.assertIn("at most 1 pages", caught.exception.message)

    def test_text_duplicate_page_markers_are_rejected(self) -> None:
        path = self.write_lesson(
            "duplicate_markers.txt",
            "--- Page 1 ---\n"
            "A cell membrane controls what enters and leaves the cell.\n"
            "--- Page 1 ---\n"
            "The nucleus contains genetic material and controls the cell.\n",
        )
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_text_markers_without_text_are_rejected(self) -> None:
        path = self.write_lesson(
            "empty_pages.txt",
            "--- Page 1 ---\n\n--- Page 2 ---\n",
        )
        with self.assertRaises(ValidationError):
            load_lesson_file(path, self.config)

    def test_find_page_returns_none_for_unknown_page(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        self.assertEqual(find_page(lesson, 2)["page"], 2)
        self.assertIsNone(find_page(lesson, 99))
