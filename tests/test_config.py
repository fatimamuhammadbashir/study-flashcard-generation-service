from __future__ import annotations

import copy
import json
import unittest

from src.config import load_config, validate_config
from src.errors import ValidationError

from tests.helpers import TempProjectCase


class ConfigTests(TempProjectCase):
    def test_default_config_loads(self) -> None:
        config = load_config()
        self.assertEqual(config["version"], "1.0")
        self.assertGreater(config["generation"]["max_cards"], 0)
        self.assertIn("pending", config["review"]["statuses"])

    def test_missing_required_key_is_rejected(self) -> None:
        config = copy.deepcopy(self.config)
        del config["generation"]
        with self.assertRaises(ValidationError):
            validate_config(config)

    def test_input_and_generation_must_be_objects(self) -> None:
        for key in ("input", "generation"):
            config = copy.deepcopy(self.config)
            config[key] = []
            with self.subTest(key=key):
                with self.assertRaises(ValidationError):
                    validate_config(config)

    def test_min_characters_must_be_less_than_max(self) -> None:
        config = copy.deepcopy(self.config)
        config["input"]["min_characters"] = config["input"]["max_characters"]
        with self.assertRaises(ValidationError):
            validate_config(config)

    def test_bad_extension_is_rejected(self) -> None:
        config = copy.deepcopy(self.config)
        config["input"]["allowed_extensions"] = ["txt"]
        with self.assertRaises(ValidationError):
            validate_config(config)

    def test_similarity_must_be_in_range(self) -> None:
        for value in (0, -0.1, 1.1, "0.8"):
            config = copy.deepcopy(self.config)
            config["generation"]["duplicate_similarity"] = value
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validate_config(config)

    def test_review_statuses_must_be_complete(self) -> None:
        config = copy.deepcopy(self.config)
        config["review"]["statuses"] = ["pending", "approved"]
        with self.assertRaises(ValidationError):
            validate_config(config)

    def test_storage_paths_must_be_non_empty(self) -> None:
        config = copy.deepcopy(self.config)
        config["storage"]["decks_dir"] = " "
        with self.assertRaises(ValidationError):
            validate_config(config)

    def test_invalid_json_config_is_rejected(self) -> None:
        path = self.tmp / "bad.json"
        path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValidationError) as caught:
            load_config(path)
        self.assertIn("not valid JSON", caught.exception.message)

    def test_missing_config_file_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            load_config(self.tmp / "missing.json")

    def test_non_object_config_is_rejected(self) -> None:
        path = self.tmp / "list.json"
        path.write_text(json.dumps([]), encoding="utf-8")
        with self.assertRaises(ValidationError):
            load_config(path)
