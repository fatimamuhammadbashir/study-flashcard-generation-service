"""Lesson upload parsing and validation with page references."""

from __future__ import annotations

import json
import re
from pathlib import Path

from .errors import ValidationError
from .text_processing import normalize_text, word_count

PAGE_MARKER_RE = re.compile(
    r"^(?:---\s*Page\s+(?P<dash>\d+)\s*---|\[Page\s+(?P<bracket>\d+)\])\s*$",
    re.IGNORECASE,
)


def load_lesson_file(path: str | Path, config: dict) -> dict:
    lesson_path = Path(path)
    if not lesson_path.exists():
        raise ValidationError(f"Lesson file not found: {lesson_path.name}", field="lesson")
    if not lesson_path.is_file():
        raise ValidationError(f"Lesson path is not a file: {lesson_path.name}", field="lesson")
    allowed = {extension.casefold() for extension in config["input"]["allowed_extensions"]}
    if lesson_path.suffix.casefold() not in allowed:
        raise ValidationError(
            f"Unsupported lesson type: {lesson_path.suffix or '(no extension)'}",
            field="lesson",
            details={"allowed_extensions": sorted(allowed)},
        )
    try:
        raw = lesson_path.read_bytes()
    except OSError as exc:
        raise ValidationError(
            f"Could not read lesson: {lesson_path.name}",
            details=str(exc),
        ) from None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError(
            "Lesson file must be UTF-8 encoded.",
            field="lesson",
            details=f"byte {exc.start}",
        ) from None

    return parse_lesson_text(text, config, source=lesson_path.name)


def parse_lesson_text(
    text: str,
    config: dict,
    *,
    source: str = "pasted-lesson.txt",
    title: str | None = None,
    subject: str | None = None,
) -> dict:
    """Parse pasted lesson text without touching the filesystem.

    ``source`` controls how the text is interpreted: a ``.json`` source uses
    the structured lesson format, while any other source is treated as
    page-marked plain text. Optional title and subject values override the
    values found in the source.
    """
    if not isinstance(text, str):
        raise ValidationError("Lesson text must be a string.", field="lesson")
    text = text.lstrip("\ufeff")
    source_name = Path(source).name or "pasted-lesson.txt"
    source_path = Path(source_name)

    if source_path.suffix.casefold() == ".json":
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValidationError(
                f"Lesson JSON is not valid: {source_name}",
                details=f"line {exc.lineno}, column {exc.colno}",
            ) from None
        lesson = _lesson_from_json(payload, source_path, config)
    else:
        lesson = _lesson_from_text(text, source_path, config)

    if title is not None:
        if not isinstance(title, str) or not title.strip():
            raise ValidationError("Lesson title must be a non-empty string.", field="title")
        lesson["title"] = title.strip()
    if subject is not None:
        if not isinstance(subject, str) or not subject.strip():
            raise ValidationError("Lesson subject must be a non-empty string.", field="subject")
        lesson["subject"] = subject.strip()

    lesson["source"] = source_name
    lesson["characters"] = sum(len(page["text"]) for page in lesson["pages"])
    lesson["word_count"] = word_count(lesson["full_text"])
    return lesson


def _lesson_from_json(payload: object, path: Path, config: dict) -> dict:
    if not isinstance(payload, dict):
        raise ValidationError("Lesson JSON must contain an object.", field="lesson")
    title = payload.get("title", path.stem.replace("_", " ").title())
    subject = payload.get("subject", "General")
    pages = payload.get("pages")
    if not isinstance(title, str) or not title.strip():
        raise ValidationError("Lesson title must be a non-empty string.", field="title")
    if not isinstance(subject, str) or not subject.strip():
        raise ValidationError("Lesson subject must be a non-empty string.", field="subject")
    if not isinstance(pages, list) or not pages:
        raise ValidationError("Lesson must contain a non-empty pages list.", field="pages")
    if len(pages) > config["input"]["max_pages"]:
        raise ValidationError(
            f"Lesson must contain at most {config['input']['max_pages']} pages.",
            field="pages",
        )
    clean_pages: list[dict] = []
    seen_pages: set[int] = set()
    for index, item in enumerate(pages):
        if not isinstance(item, dict):
            raise ValidationError(f"pages[{index}] must be an object.", field="pages")
        page_number = item.get("page")
        if not isinstance(page_number, int) or isinstance(page_number, bool) or page_number < 1:
            raise ValidationError(
                f"pages[{index}].page must be a positive whole number.",
                field="pages",
            )
        if page_number in seen_pages:
            raise ValidationError(f"Duplicate page number: {page_number}", field="pages")
        seen_pages.add(page_number)
        raw_text = item.get("text", "")
        if not isinstance(raw_text, str):
            raise ValidationError(f"pages[{index}].text must be a string.", field="pages")
        page_text = normalize_text(raw_text)
        if not page_text:
            raise ValidationError(f"Page {page_number} must contain text.", field="pages")
        clean_pages.append({"page": page_number, "text": page_text})
    clean_pages.sort(key=lambda page: page["page"])
    return _build_lesson(title.strip(), subject.strip(), clean_pages, config)


def _lesson_from_text(text: str, path: Path, config: dict) -> dict:
    normalized = normalize_text(text)
    lines = normalized.splitlines()
    default_title = path.stem.replace("_", " ").title()
    has_markers = any(PAGE_MARKER_RE.match(line.strip()) for line in lines)
    if not has_markers:
        # Without page markers the whole file is page 1.
        return _build_lesson(
            default_title,
            "General",
            [{"page": 1, "text": normalized}],
            config,
        )

    pages: list[dict] = []
    current_page: int | None = None
    current_lines: list[str] = []
    seen_pages: set[int] = set()
    title = ""

    def flush() -> None:
        if current_page is None:
            return
        page_text = normalize_text("\n".join(current_lines))
        if page_text:
            pages.append({"page": current_page, "text": page_text})

    for line in lines:
        marker = PAGE_MARKER_RE.match(line.strip())
        if marker:
            flush()
            page_number = int(marker.group("dash") or marker.group("bracket"))
            if page_number in seen_pages:
                raise ValidationError(f"Duplicate page number: {page_number}", field="pages")
            seen_pages.add(page_number)
            current_page = page_number
            current_lines = []
            continue
        if current_page is None:
            if line.strip() and not title:
                title = line.strip()
            continue
        current_lines.append(line)
    flush()
    if not pages:
        raise ValidationError("Lesson must contain at least one page with text.", field="pages")
    if len(pages) > config["input"]["max_pages"]:
        raise ValidationError(
            f"Lesson must contain at most {config['input']['max_pages']} pages.",
            field="pages",
        )
    return _build_lesson(title or default_title, "General", pages, config)


def _build_lesson(title: str, subject: str, pages: list[dict], config: dict) -> dict:
    total_chars = sum(len(page["text"]) for page in pages)
    if total_chars < config["input"]["min_characters"]:
        raise ValidationError(
            f"Lesson is too short; minimum is {config['input']['min_characters']} characters.",
            field="lesson",
        )
    if total_chars > config["input"]["max_characters"]:
        raise ValidationError(
            f"Lesson is too long; maximum is {config['input']['max_characters']} characters.",
            field="lesson",
        )
    full_text = "\n\n".join(page["text"] for page in pages)
    return {
        "title": title,
        "subject": subject,
        "pages": pages,
        "full_text": full_text,
        "page_count": len(pages),
    }


def find_page(lesson: dict, page_number: int) -> dict | None:
    return next((page for page in lesson["pages"] if page["page"] == page_number), None)
