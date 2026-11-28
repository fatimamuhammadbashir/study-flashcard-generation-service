from __future__ import annotations

import copy
import unittest

from src.generator import generate_candidates
from src.lesson_input import load_lesson_file

from tests.helpers import LESSONS, TempProjectCase


class GeneratorTests(TempProjectCase):
    def test_photosynthesis_generates_candidates_with_sources(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        self.assertEqual(len(candidates), 9)
        self.assertEqual(
            [candidate["candidate_id"] for candidate in candidates],
            [f"CAND-{index:03d}" for index in range(1, 10)],
        )
        for candidate in candidates:
            with self.subTest(candidate=candidate["candidate_id"]):
                self.assertIn(candidate["page"], {1, 2, 3})
                self.assertTrue(candidate["source_excerpt"])
                if candidate["rule"] == "cloze":
                    self.assertTrue(candidate["question"].startswith("Fill in the blank:"))
                else:
                    self.assertTrue(candidate["question"].endswith("?"))
                self.assertIn(
                    candidate["answer"].casefold(),
                    candidate["source_excerpt"].casefold(),
                )

    def test_function_question_is_generated(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        function_cards = [card for card in candidates if card["rule"] == "function"]
        self.assertEqual(len(function_cards), 1)
        self.assertEqual(
            function_cards[0]["question"],
            "What is the function of chlorophyll?",
        )
        self.assertEqual(function_cards[0]["answer"], "to absorb light")

    def test_plural_definition_uses_are(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        questions = {candidate["question"] for candidate in candidates}
        self.assertIn("What are chloroplasts?", questions)

    def test_requires_question_uses_base_verb(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        questions = {candidate["question"] for candidate in candidates}
        self.assertIn("What does photosynthesis require?", questions)
        self.assertNotIn("What does photosynthesis requires?", questions)

    def test_historical_date_question_is_generated(self) -> None:
        lesson = load_lesson_file(LESSONS / "ancient_egypt.txt", self.config)
        candidates = generate_candidates(lesson, self.config)
        by_question = {candidate["question"]: candidate for candidate in candidates}
        self.assertIn("When did the Battle of the Nile take place?", by_question)
        self.assertEqual(
            by_question["When did the Battle of the Nile take place?"]["answer"],
            "1798",
        )
        self.assertEqual(
            by_question["When did the Battle of the Nile take place?"]["page"],
            2,
        )
        self.assertIn("When was the Great Pyramid of Giza built?", by_question)
        self.assertEqual(
            by_question["When was the Great Pyramid of Giza built?"]["answer"],
            "2560 BCE",
        )

    def test_meta_instruction_is_not_turned_into_a_card(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        text = " ".join(
            f"{candidate['question']} {candidate['answer']} {candidate['source_excerpt']}"
            for candidate in candidates
        ).casefold()
        self.assertNotIn("revise every night", text)
        self.assertNotIn("it is important", text)

    def test_max_cards_is_respected(self) -> None:
        config = copy.deepcopy(self.config)
        config["generation"]["max_cards"] = 2
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", config)
        candidates = generate_candidates(lesson, config)
        self.assertEqual(len(candidates), 2)

    def test_short_sentences_do_not_generate_cards(self) -> None:
        path = self.write_lesson(
            "short_sentences.txt",
            "Cells are small. Cells grow. Cells divide. Cells adapt. "
            "Cells respond. Cells repair. Cells communicate. Cells specialise. "
            "Cells are alive. Cells need energy. Cells make proteins. Cells copy DNA.",
        )
        lesson = load_lesson_file(path, self.config)
        candidates = generate_candidates(lesson, self.config)
        self.assertEqual(candidates, [])

    def test_page_heading_is_not_turned_into_a_card(self) -> None:
        path = self.write_lesson(
            "heading.json",
            {
                "title": "Heading Test",
                "subject": "Science",
                "pages": [
                    {
                        "page": 1,
                        "text": (
                            "Photosynthesis\n"
                            "Photosynthesis is the process by which green plants make food "
                            "using sunlight and water."
                        ),
                    }
                ],
            },
        )
        lesson = load_lesson_file(path, self.config)
        candidates = generate_candidates(lesson, self.config)
        self.assertTrue(candidates)
        self.assertFalse(
            any(candidate["question"] == "What is photosynthesis?" and candidate["answer"] == "Photosynthesis" for candidate in candidates)
        )

    def test_cloze_candidate_has_page_and_excerpt(self) -> None:
        lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)
        candidates = generate_candidates(lesson, self.config)
        cloze_cards = [candidate for candidate in candidates if candidate["rule"] == "cloze"]
        self.assertTrue(cloze_cards)
        for card in cloze_cards:
            self.assertIsInstance(card["page"], int)
            self.assertTrue(card["source_excerpt"])
