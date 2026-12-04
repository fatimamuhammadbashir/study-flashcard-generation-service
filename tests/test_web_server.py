"""Tests for the Lesson Foundry browser API and static hosting."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from src.config import load_config
from src.service import StudyService
from src.storage import DeckStore
from src.web_server import create_web_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LESSON_TEXT = (PROJECT_ROOT / "data" / "lessons" / "ancient_egypt.txt").read_text(
    encoding="utf-8"
)


def request(url: str, headers: dict | None = None, data: bytes | None = None):
    try:
        with urlopen(
            Request(url, headers=headers or {}, data=data), timeout=10
        ) as response:
            return response.status, dict(response.headers), response.read()
    except HTTPError as exc:
        return exc.code, dict(exc.headers), exc.read()


def request_json(url: str, headers: dict | None = None, data: bytes | None = None):
    status, response_headers, body = request(url, headers=headers, data=data)
    return status, response_headers, json.loads(body.decode("utf-8"))


def post_json(url: str, payload: dict | str, headers: dict | None = None):
    body = (
        payload.encode("utf-8")
        if isinstance(payload, str)
        else json.dumps(payload).encode("utf-8")
    )
    merged = {"Content-Type": "application/json"}
    merged.update(headers or {})
    return request_json(url, headers=merged, data=body)


class WebServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        root = Path(self.temporary.name)
        self.store_root = root / "var"
        self.static_dir = root / "dist"
        self.static_dir.mkdir()
        (self.static_dir / "index.html").write_text(
            '<!doctype html><html><body><div id="root">Lesson Foundry</div></body></html>',
            encoding="utf-8",
        )
        assets = self.static_dir / "assets"
        assets.mkdir()
        (assets / "app.js").write_text("console.log('lesson foundry')", encoding="utf-8")
        self.service = StudyService(load_config(), DeckStore(self.store_root))
        self.server = create_web_server(
            self.service,
            host="127.0.0.1",
            port=0,
            static_dir=self.static_dir,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def get(self, path: str, params: dict | None = None):
        url = self.base_url + path
        if params:
            url += "?" + urlencode(params)
        return request_json(url)

    def generate(self):
        return post_json(
            self.base_url + "/api/decks",
            {
                "text": LESSON_TEXT,
                "source": "ancient_egypt.txt",
                "title": "Ancient Egypt",
                "subject": "History",
            },
        )

    def test_health_and_security_headers(self):
        status, headers, payload = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "study-flashcard-generation")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")

    def test_meta_has_limits_samples_and_counts(self):
        status, _, payload = self.get("/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(payload["input"]["min_characters"], 100)
        self.assertEqual(payload["input"]["max_pages"], 30)
        self.assertEqual(payload["generation"]["max_cards"], 30)
        self.assertGreaterEqual(len(payload["lessons"]), 5)
        self.assertIn("counts", payload)

    def test_lessons_list_and_detail(self):
        status, _, payload = self.get("/api/lessons")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["count"], 5)
        ids = [item["id"] for item in payload["lessons"]]
        self.assertIn("photosynthesis", ids)

        status, _, lesson = self.get("/api/lessons/photosynthesis")
        self.assertEqual(status, 200)
        self.assertEqual(lesson["title"], "Photosynthesis")
        self.assertIn("text", lesson)

        status, _, missing = self.get("/api/lessons/not-a-lesson")
        self.assertEqual(status, 404)
        self.assertEqual(missing["error"]["type"], "storage_error")

    def test_validate_reports_pages(self):
        status, _, payload = post_json(
            self.base_url + "/api/validate",
            {"text": LESSON_TEXT, "source": "ancient_egypt.txt"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["valid"])
        self.assertGreaterEqual(payload["page_count"], 2)
        self.assertEqual(payload["limits"]["min_characters"], 100)

    def test_validate_rejects_short_text(self):
        status, _, payload = post_json(
            self.base_url + "/api/validate",
            {"text": "Too short."},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["type"], "validation_error")

    def test_generate_list_load_and_review(self):
        status, _, payload = self.generate()
        self.assertEqual(status, 201)
        deck = payload["deck"]
        self.assertGreaterEqual(len(deck["cards"]), 1)
        self.assertNotIn("full_text", deck["lesson"])
        deck_id = deck["deck_id"]

        status, _, listed = self.get("/api/decks")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(listed["count"], 1)
        self.assertEqual(listed["decks"][0]["deck_id"], deck_id)

        status, _, loaded = self.get(f"/api/decks/{deck_id}")
        self.assertEqual(status, 200)
        self.assertEqual(loaded["deck_id"], deck_id)
        card_id = loaded["cards"][0]["card_id"]

        status, _, reviewed = post_json(
            self.base_url + f"/api/decks/{deck_id}/review",
            {"action": "approve", "card_id": card_id, "actor": "QA"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(reviewed["card"]["status"], "approved")
        self.assertEqual(reviewed["review_summary"]["approved"], 1)

    def test_unsupported_edit_requires_override(self):
        _, _, payload = self.generate()
        deck_id = payload["deck"]["deck_id"]
        status, _, error = post_json(
            self.base_url + f"/api/decks/{deck_id}/review",
            {
                "action": "edit",
                "card_id": "FC-001",
                "question": "What is the moon made of?",
                "answer": "green cheese",
            },
        )
        self.assertEqual(status, 400)
        self.assertEqual(error["error"]["type"], "grounding_error")

        status, _, accepted = post_json(
            self.base_url + f"/api/decks/{deck_id}/review",
            {
                "action": "edit",
                "card_id": "FC-001",
                "question": "What is the moon made of?",
                "answer": "green cheese",
                "allow_unsupported": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertTrue(accepted["card"]["override"])
        self.assertEqual(accepted["quality_status"], "needs_attention")

    def test_export_returns_selected_cards(self):
        _, _, payload = self.generate()
        deck_id = payload["deck"]["deck_id"]
        for card in payload["deck"]["cards"]:
            post_json(
                self.base_url + f"/api/decks/{deck_id}/review",
                {"action": "approve", "card_id": card["card_id"], "actor": "QA"},
            )
        status, _, export = self.get(
            f"/api/decks/{deck_id}/export", {"format": "csv", "status": "approved"}
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(export["card_count"], 1)
        self.assertIn("card_id,question,answer", export["content"])

    def test_failures_list(self):
        status, _, payload = self.get("/api/failures")
        self.assertEqual(status, 200)
        self.assertIn("records", payload)
        self.assertNotIn("full_text", json.dumps(payload))

    def test_unknown_api_endpoint(self):
        status, _, payload = self.get("/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["type"], "not_found")

    def test_static_spa_fallback_and_assets(self):
        status, headers, body = request(self.base_url + "/decks/DECK-1")
        self.assertEqual(status, 200)
        self.assertIn(b"Lesson Foundry", body)
        self.assertIn("Content-Security-Policy", headers)

        status, _, body = request(self.base_url + "/assets/app.js")
        self.assertEqual(status, 200)
        self.assertIn(b"lesson foundry", body)

    def test_json_content_type_is_required(self):
        status, _, payload = post_json(
            self.base_url + "/api/validate",
            '{"text":"hello"}',
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"]["type"], "unsupported_media_type")


if __name__ == "__main__":
    unittest.main()
