from __future__ import annotations

import unittest

from src.duplicates import find_all_duplicates, find_duplicate, similarity


def card(card_id: str, question: str, answer: str) -> dict:
    return {"card_id": card_id, "question": question, "answer": answer}


class DuplicateTests(unittest.TestCase):
    def test_identical_cards_have_full_similarity(self) -> None:
        left = card("FC-001", "What is photosynthesis?", "the process plants use to make food")
        right = card("FC-002", "What is photosynthesis?", "the process plants use to make food")
        self.assertEqual(similarity(left, right), 1.0)

    def test_similarity_is_symmetric(self) -> None:
        left = card("FC-001", "What is photosynthesis?", "the process plants use to make food")
        right = card("FC-002", "What is photosynthesis?", "the process plants use to make glucose")
        self.assertEqual(similarity(left, right), similarity(right, left))

    def test_different_cards_are_below_threshold(self) -> None:
        left = card("FC-001", "What is photosynthesis?", "the process plants use to make food")
        right = card("FC-002", "When did the battle take place?", "1798")
        self.assertLess(similarity(left, right), 0.5)

    def test_find_duplicate_returns_best_match(self) -> None:
        accepted = [
            card("FC-001", "What is photosynthesis?", "the process plants use to make food"),
            card("FC-002", "What is chlorophyll?", "the green pigment in leaves"),
        ]
        candidate = card(
            "CAND-003",
            "What is photosynthesis?",
            "the process plants use to make food",
        )
        match = find_duplicate(candidate, accepted, 0.82)
        self.assertIsNotNone(match)
        self.assertEqual(match["duplicate_of"], "FC-001")
        self.assertEqual(match["similarity"], 1.0)
        self.assertTrue(match["duplicate"])

    def test_threshold_can_exclude_near_duplicates(self) -> None:
        accepted = [
            card("FC-001", "What is photosynthesis?", "the process plants use to make food")
        ]
        candidate = card(
            "CAND-002",
            "What is photosynthesis?",
            "the process plants use to make glucose",
        )
        self.assertIsNone(find_duplicate(candidate, accepted, 1.0))

    def test_find_all_duplicates_reports_each_duplicate(self) -> None:
        cards = [
            card("FC-001", "What is photosynthesis?", "the process plants use to make food"),
            card("FC-002", "What is photosynthesis?", "the process plants use to make food"),
            card("FC-003", "What is chlorophyll?", "the green pigment in leaves"),
        ]
        duplicates = find_all_duplicates(cards, 0.82)
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]["card"], "FC-002")
        self.assertEqual(duplicates[0]["duplicate_of"], "FC-001")

    def test_no_duplicates_when_all_cards_are_distinct(self) -> None:
        cards = [
            card("FC-001", "What is photosynthesis?", "the process plants use to make food"),
            card("FC-002", "What is chlorophyll?", "the green pigment in leaves"),
            card("FC-003", "When did the battle take place?", "1798"),
        ]
        self.assertEqual(find_all_duplicates(cards, 0.82), [])
