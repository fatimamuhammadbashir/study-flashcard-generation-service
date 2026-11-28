from __future__ import annotations

import copy
import unittest

from src.lesson_input import load_lesson_file
from src.validator import contains_phrase, validate_candidate

from tests.helpers import LESSONS, TempProjectCase


class ValidatorTests(TempProjectCase):
    def setUp(self) -> None:
        super().setUp()
        self.lesson = load_lesson_file(LESSONS / "photosynthesis.json", self.config)

    def candidate(self, **overrides: object) -> dict:
        candidate = {
            "question": "What is photosynthesis?",
            "answer": "the process by which green plants make food using sunlight",
            "page": 1,
            "source_excerpt": (
                "Photosynthesis is the process by which green plants make food "
                "using sunlight."
            ),
            "term": "Photosynthesis",
        }
        candidate.update(overrides)
        return candidate

    def test_grounded_candidate_passes_every_check(self) -> None:
        result = validate_candidate(self.candidate(), self.lesson, self.config)
        self.assertTrue(result["grounded"])
        self.assertEqual(result["reasons"], [])
        self.assertTrue(all(check["passed"] for check in result["checks"]))
        self.assertIn("answer_on_page", {check["id"] for check in result["checks"]})

    def test_unsupported_answer_is_rejected(self) -> None:
        result = validate_candidate(
            self.candidate(answer="the process that happens inside the moon"),
            self.lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Answer is not grounded in the supplied lesson.", result["reasons"])

    def test_answer_from_another_page_is_rejected(self) -> None:
        result = validate_candidate(
            self.candidate(
                answer="organelles found in plant cells",
                page=1,
                source_excerpt="Chloroplasts are organelles found in plant cells.",
                term="Chloroplasts",
                question="What are chloroplasts?",
            ),
            self.lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Answer does not appear on the cited page.", result["reasons"])

    def test_excerpt_must_contain_the_answer(self) -> None:
        result = validate_candidate(
            self.candidate(
                source_excerpt="Chlorophyll is the green pigment that absorbs light energy."
            ),
            self.lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Answer does not appear in the source excerpt.", result["reasons"])

    def test_excerpt_must_appear_on_the_cited_page(self) -> None:
        result = validate_candidate(
            self.candidate(
                source_excerpt=(
                    "Chloroplasts are organelles found in plant cells."
                )
            ),
            self.lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn(
            "Source excerpt does not appear on the cited page.",
            result["reasons"],
        )

    def test_pronoun_question_term_is_rejected(self) -> None:
        lesson = load_lesson_file(LESSONS / "grounding_edge_cases.txt", self.config)
        result = validate_candidate(
            {
                "question": "What is it?",
                "answer": "a thin layer around the cell",
                "page": 1,
                "source_excerpt": "It is a thin layer around the cell.",
                "term": "It",
            },
            lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn(
            "Question refers to a pronoun rather than a lesson term.",
            result["reasons"],
        )

    def test_generic_answer_is_rejected(self) -> None:
        result = validate_candidate(
            {
                "question": "What is the cell?",
                "answer": "it",
                "page": 1,
                "source_excerpt": "It is a thin layer around the cell.",
                "term": "cell",
            },
            load_lesson_file(LESSONS / "grounding_edge_cases.txt", self.config),
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Answer is too generic or too short.", result["reasons"])

    def test_question_equal_to_answer_is_rejected(self) -> None:
        result = validate_candidate(
            self.candidate(question="membrane", answer="membrane"),
            self.lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Question and answer are identical.", result["reasons"])

    def test_long_answer_is_rejected(self) -> None:
        config = copy.deepcopy(self.config)
        config["generation"]["max_answer_characters"] = 10
        result = validate_candidate(self.candidate(), self.lesson, config)
        self.assertFalse(result["grounded"])
        self.assertIn("Answer is too long.", result["reasons"])

    def test_answer_must_be_a_whole_phrase(self) -> None:
        lesson = load_lesson_file(
            self.write_lesson(
                "category.json",
                self.lesson_json(
                    "A category is a group of things. "
                    "The category system helps scientists organise living things. "
                    "Scientists use categories to compare living things."
                ),
            ),
            self.config,
        )
        result = validate_candidate(
            {
                "question": "What is a cat?",
                "answer": "cat",
                "page": 1,
                "source_excerpt": "A category is a group of things.",
                "term": "cat",
            },
            lesson,
            self.config,
        )
        self.assertFalse(result["grounded"])
        self.assertIn("Answer is not grounded in the supplied lesson.", result["reasons"])

    def test_missing_question_and_answer_returns_false(self) -> None:
        result = validate_candidate({}, self.lesson, self.config)
        self.assertFalse(result["grounded"])
        self.assertEqual(
            [check["id"] for check in result["checks"]],
            ["question_present", "answer_present"],
        )

    def test_missing_page_is_rejected(self) -> None:
        result = validate_candidate(self.candidate(page=None), self.lesson, self.config)
        self.assertFalse(result["grounded"])
        self.assertIn("Source page None does not exist.", result["reasons"])

    def test_contains_phrase_uses_word_boundaries(self) -> None:
        self.assertTrue(contains_phrase("a category is here", "category"))
        self.assertFalse(contains_phrase("a category is here", "cat"))
        self.assertTrue(contains_phrase("the value is 1798.", "1798"))
        self.assertFalse(contains_phrase("", "anything"))
