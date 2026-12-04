"""Local web server and JSON API for the flashcard browser application.

The deterministic generator, validator, review rules and storage layer are
reused unchanged. This module adds a small JSON API, static hosting for the
built React app, and the safety headers needed by a browser client.
"""

from __future__ import annotations

import json
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import __version__
from .errors import AppError, StorageError
from .service import StudyService
from .storage import DECK_ID_RE

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATIC_DIR = PROJECT_ROOT / "frontend" / "dist"
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
)
MAX_BODY_BYTES = 256 * 1024

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

STATIC_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "base-uri 'none'; "
    "form-action 'none'; "
    "frame-ancestors 'none'"
)


class HttpError(Exception):
    def __init__(self, status: int, error_type: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.error_type = error_type
        self.message = message


def _as_int(value: str, name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number.") from None


def _limit(params: dict, name: str, default: int, maximum: int) -> int:
    if name not in params:
        return default
    value = _as_int(params[name][0], name)
    if value < 1 or value > maximum:
        raise ValueError(f"{name} must be between 1 and {maximum}.")
    return value


def _public_deck(deck: dict) -> dict:
    """Return a browser-friendly deck without the full lesson snapshot."""
    lesson = deck.get("lesson", {})
    return {
        "schema_version": deck.get("schema_version"),
        "deck_id": deck["deck_id"],
        "created_at": deck.get("created_at"),
        "updated_at": deck.get("updated_at"),
        "lesson": {
            "title": lesson.get("title"),
            "subject": lesson.get("subject"),
            "source": lesson.get("source"),
            "page_count": lesson.get("page_count"),
        },
        "cards": deck.get("cards", []),
        "rejected_candidates": deck.get("rejected_candidates", []),
        "duplicates": deck.get("duplicates", []),
        "summary": deck.get("summary", {}),
        "review_summary": deck.get("review_summary", {}),
        "quality_checks": deck.get("quality_checks", {}),
        "quality_status": deck.get("quality_status"),
        "review_history": deck.get("review_history", []),
    }


def _counts(service: StudyService) -> dict:
    return service.counts()


class StudyHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address,
        service: StudyService,
        *,
        static_dir: str | Path | None = None,
        cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
    ) -> None:
        super().__init__(address, WebHandler)
        self.service = service
        self.static_dir = Path(static_dir) if static_dir else DEFAULT_STATIC_DIR
        self.cors_origins = set(cors_origins)


class WebHandler(BaseHTTPRequestHandler):
    server_version = f"LessonFoundry/{__version__}"

    @property
    def app_server(self) -> StudyHTTPServer:
        return self.server  # type: ignore[return-value]

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        return

    def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib naming
        self.send_response(204)
        self._cors_headers()
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        params = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if path == "/api" or path.startswith("/api/"):
                api_path = path[4:].rstrip("/") or "/"
                self._handle_api_get(api_path, params)
                return
            self._serve_static(path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except StorageError as exc:
            status = 404 if "not found" in exc.message.casefold() else 400
            self._send_json(status, exc.to_dict())
        except AppError as exc:
            self._send_json(400, exc.to_dict())
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if not (path == "/api" or path.startswith("/api/")):
                self._error(404, "not_found", "Unknown API endpoint.")
                return
            api_path = path[4:].rstrip("/") or "/"
            self._handle_api_post(api_path)
        except HttpError as exc:
            self._error(exc.status, exc.error_type, exc.message)
        except StorageError as exc:
            status = 404 if "not found" in exc.message.casefold() else 400
            self._send_json(status, exc.to_dict())
        except AppError as exc:
            self._send_json(400, exc.to_dict())
        except ValueError as exc:
            self._error(400, "invalid_request", str(exc))
        except Exception as exc:  # pragma: no cover - defensive boundary
            print(f"Unexpected server error: {exc}", file=sys.stderr)
            self._error(500, "internal_error", "Unexpected server error.")

    def _handle_api_get(self, path: str, params: dict) -> None:
        service = self.app_server.service

        if path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": "study-flashcard-generation",
                    "version": __version__,
                    **_counts(service),
                },
            )
            return

        if path == "/meta":
            config = service.config
            self._send_json(
                200,
                {
                    "service": "study-flashcard-generation",
                    "version": __version__,
                    "input": {
                        "min_characters": config["input"]["min_characters"],
                        "max_characters": config["input"]["max_characters"],
                        "max_pages": config["input"]["max_pages"],
                        "allowed_extensions": config["input"]["allowed_extensions"],
                    },
                    "generation": {
                        "max_cards": config["generation"]["max_cards"],
                        "max_answer_characters": config["generation"][
                            "max_answer_characters"
                        ],
                        "duplicate_similarity": config["generation"][
                            "duplicate_similarity"
                        ],
                    },
                    "review": {"statuses": config["review"]["statuses"]},
                    "lessons": service.list_lessons(),
                    "counts": _counts(service),
                },
            )
            return

        if path == "/lessons":
            lessons = service.list_lessons()
            self._send_json(200, {"count": len(lessons), "lessons": lessons})
            return

        if path.startswith("/lessons/"):
            lesson_id = path[len("/lessons/") :]
            self._send_json(200, service.lesson_detail(lesson_id))
            return

        if path == "/decks":
            limit = _limit(params, "limit", 20, 200)
            decks = service.decks(limit=limit)
            self._send_json(200, {"count": len(decks), "decks": decks})
            return

        if path.startswith("/decks/") and path.endswith("/export"):
            deck_id = path[len("/decks/") : -len("/export")].strip("/")
            if not DECK_ID_RE.match(deck_id):
                self._error(404, "not_found", "Unknown saved deck.")
                return
            format_name = params.get("format", ["csv"])[0]
            if format_name not in {"csv", "md", "json"}:
                raise ValueError("format must be csv, md or json.")
            status = params.get("status", ["approved"])[0]
            if status not in {"approved", "all", "pending", "rejected"}:
                raise ValueError("status must be approved, all, pending or rejected.")
            include_overrides = params.get("include_overrides", ["0"])[0].lower() in {
                "1",
                "true",
                "yes",
            }
            export = service.export(
                deck_id,
                format_name=format_name,
                status=status,
                include_overrides=include_overrides,
            )
            self._send_json(200, export)
            return

        if path.startswith("/decks/"):
            deck_id = path[len("/decks/") :]
            if not DECK_ID_RE.match(deck_id):
                self._error(404, "not_found", "Unknown saved deck.")
                return
            self._send_json(200, _public_deck(service.deck(deck_id)))
            return

        if path == "/failures":
            limit = _limit(params, "limit", 20, 100)
            records = service.failures(limit=limit)
            self._send_json(200, {"count": len(records), "records": records})
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    def _handle_api_post(self, path: str) -> None:
        service = self.app_server.service

        if path == "/validate":
            payload = self._read_json()
            text = self._text_field(payload)
            options = self._lesson_options(payload)
            self._send_json(200, service.validate_text(text, **options))
            return

        if path == "/decks":
            payload = self._read_json()
            text = self._text_field(payload)
            options = self._lesson_options(payload)
            deck, saved_path = service.generate_text(text, **options)
            self._send_json(
                201,
                {
                    "deck": _public_deck(deck),
                    "saved": {
                        "deck_id": deck["deck_id"],
                        "path": f"decks/{saved_path.name}",
                    },
                },
            )
            return

        if path.startswith("/decks/") and path.endswith("/review"):
            deck_id = path[len("/decks/") : -len("/review")].strip("/")
            if not DECK_ID_RE.match(deck_id):
                self._error(404, "not_found", "Unknown saved deck.")
                return
            payload = self._read_json()
            action = payload.get("action")
            if not isinstance(action, str) or action not in {"approve", "reject", "edit"}:
                raise HttpError(
                    400,
                    "invalid_request",
                    "action must be approve, reject or edit.",
                )
            card_id = payload.get("card_id")
            if not isinstance(card_id, str) or not card_id.strip():
                raise HttpError(400, "invalid_request", "card_id is required.")
            question = payload.get("question")
            answer = payload.get("answer")
            if question is not None and not isinstance(question, str):
                raise HttpError(400, "invalid_request", "question must be a string.")
            if answer is not None and not isinstance(answer, str):
                raise HttpError(400, "invalid_request", "answer must be a string.")
            actor = payload.get("actor", "Teacher")
            if not isinstance(actor, str) or not actor.strip():
                actor = "Teacher"
            note = payload.get("note", "")
            if not isinstance(note, str):
                note = ""
            allow_unsupported = payload.get("allow_unsupported", False) is True
            deck, card = service.review(
                deck_id,
                action=action,
                card_id=card_id.strip(),
                question=question,
                answer=answer,
                actor=actor.strip()[:100],
                note=note.strip()[:500],
                allow_unsupported=allow_unsupported,
            )
            self._send_json(
                200,
                {
                    "card": card,
                    "deck_id": deck["deck_id"],
                    "review_summary": deck["review_summary"],
                    "quality_status": deck["quality_status"],
                    "quality_checks": deck["quality_checks"],
                },
            )
            return

        self._error(404, "not_found", "Unknown API endpoint.")

    def _text_field(self, payload: dict) -> str:
        text = payload.get("text")
        if not isinstance(text, str):
            raise HttpError(400, "invalid_request", "text must be a string.")
        return text

    def _lesson_options(self, payload: dict) -> dict:
        options: dict[str, str | None] = {}
        source = payload.get("source", "pasted-lesson.txt")
        options["source"] = source.strip()[:160] if isinstance(source, str) and source.strip() else "pasted-lesson.txt"
        format_name = payload.get("format", "text")
        if not isinstance(format_name, str) or format_name not in {"text", "json"}:
            raise HttpError(400, "invalid_request", "format must be text or json.")
        options["format_name"] = format_name
        for name in ("title", "subject"):
            value = payload.get(name)
            if value is None:
                options[name] = None
            elif isinstance(value, str):
                options[name] = value.strip()[:200] or None
            else:
                raise HttpError(400, "invalid_request", f"{name} must be a string.")
        return options

    def _read_json(self) -> dict:
        content_type = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if content_type != "application/json":
            raise HttpError(
                415,
                "unsupported_media_type",
                "Content-Type must be application/json.",
            )
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise HttpError(411, "length_required", "Content-Length is required.")
        try:
            length = int(raw_length)
        except ValueError:
            raise HttpError(400, "invalid_request", "Invalid Content-Length.") from None
        if length < 1:
            raise HttpError(400, "invalid_request", "Request body must not be empty.")
        if length > MAX_BODY_BYTES:
            raise HttpError(413, "payload_too_large", "Request body is too large.")
        body = self.rfile.read(length)
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            raise HttpError(400, "invalid_request", "Request body must be UTF-8.") from None
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            raise HttpError(400, "invalid_request", "Request body is not valid JSON.") from None
        if not isinstance(payload, dict):
            raise HttpError(400, "invalid_request", "Request body must be a JSON object.")
        return payload

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, error_type: str, message: str) -> None:
        self._send_json(status, {"error": {"type": error_type, "message": message}})

    def _cors_headers(self) -> None:
        origin = self.headers.get("Origin")
        if origin and origin in self.app_server.cors_origins:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def _serve_static(self, path: str) -> None:
        static_dir = self.app_server.static_dir
        index = static_dir / "index.html"
        if not index.exists():
            self._error(
                404,
                "frontend_not_built",
                (
                    "Frontend build not found. Run 'npm install' and "
                    "'npm run build' inside frontend/, or use 'npm run dev'."
                ),
            )
            return

        relative = path.lstrip("/")
        candidate = (static_dir / relative).resolve() if relative else index.resolve()
        try:
            candidate.relative_to(static_dir.resolve())
        except ValueError:
            candidate = index.resolve()

        if candidate.is_file():
            self._send_file(candidate)
            return
        if Path(relative).suffix:
            self._error(404, "not_found", "Static file not found.")
            return
        self._send_file(index.resolve())

    def _send_file(self, path: Path) -> None:
        try:
            body = path.read_bytes()
        except OSError as exc:
            self._error(500, "static_error", str(exc))
            return
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        if content_type.startswith("text/html"):
            self.send_header("Content-Security-Policy", STATIC_CSP)
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)


def create_web_server(
    service: StudyService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS,
) -> StudyHTTPServer:
    return StudyHTTPServer(
        (host, port),
        service,
        static_dir=static_dir,
        cors_origins=cors_origins,
    )


def run_web_server(
    service: StudyService,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    static_dir: str | Path | None = None,
) -> int:
    server = create_web_server(
        service,
        host=host,
        port=port,
        static_dir=static_dir,
    )
    actual_host, actual_port = server.server_address[:2]
    print(f"Lesson Foundry browser app: http://{actual_host}:{actual_port}")
    print(f"Frontend build: {server.static_dir}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()
    return 0
