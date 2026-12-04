"""Command line interface for the flashcard generation service."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .errors import AppError
from .pipeline import export_deck, generate_deck, refresh_grounding, review_deck
from .storage import DeckStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flashcards",
        description="Generate grounded, teacher-reviewed flashcards from a lesson.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="Path to a JSON config file.")
    common.add_argument("--root", help="Override the runtime directory for decks and logs.")
    common.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    generate = subparsers.add_parser(
        "generate",
        parents=[common],
        help="Generate a deck from a lesson file.",
    )
    generate.add_argument("lesson", help="Path to a .json, .txt or .md lesson.")
    generate.add_argument("--out", help="Optional deck output path.")
    generate.add_argument("--deck-id", help="Optional fixed deck id.")

    show = subparsers.add_parser(
        "show",
        parents=[common],
        help="Show a saved deck and its review state.",
    )
    show.add_argument("deck", help="Path to a saved deck JSON file.")

    review = subparsers.add_parser(
        "review",
        parents=[common],
        help="Approve, reject or edit one card.",
    )
    review.add_argument("deck", help="Path to a saved deck JSON file.")
    review.add_argument("--card", required=True, help="Card id, for example FC-001.")
    review.add_argument(
        "--action",
        required=True,
        choices=["approve", "reject", "edit"],
        help="Teacher review action.",
    )
    review.add_argument("--question", help="New question for an edit.")
    review.add_argument("--answer", help="New answer for an edit.")
    review.add_argument("--actor", default="teacher", help="Reviewer name.")
    review.add_argument("--note", default="", help="Optional review note.")
    review.add_argument(
        "--allow-unsupported",
        action="store_true",
        help="Allow an edit that fails grounding checks and flag it as an override.",
    )

    export = subparsers.add_parser(
        "export",
        parents=[common],
        help="Export reviewed cards to CSV, Markdown or JSON.",
    )
    export.add_argument("deck", help="Path to a saved deck JSON file.")
    export.add_argument("--format", required=True, choices=["csv", "md", "json"])
    export.add_argument("--out", required=True, help="Output file path.")
    export.add_argument(
        "--status",
        default="approved",
        choices=["approved", "all", "pending", "rejected"],
        help="Card status to export. Defaults to approved.",
    )
    export.add_argument(
        "--include-overrides",
        action="store_true",
        help="Include teacher override cards that failed grounding checks.",
    )

    failures = subparsers.add_parser(
        "failures",
        parents=[common],
        help="Show recent rejection and duplicate log entries.",
    )
    failures.add_argument("--limit", type=int, default=20, help="Number of entries to show.")

    serve_ui = subparsers.add_parser(
        "serve-ui",
        parents=[common],
        help="Serve the built React application and its JSON API from one local port.",
    )
    serve_ui.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1).")
    serve_ui.add_argument("--port", type=int, default=8000, help="Port to bind (default: 8000).")
    serve_ui.add_argument(
        "--static-dir",
        default=None,
        help="Override the frontend build directory (default: frontend/dist).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except AppError as exc:
        if getattr(args, "json", False):
            print(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)
        else:
            print(f"Error [{exc.code}]: {exc.message}", file=sys.stderr)
            if exc.field:
                print(f"Field: {exc.field}", file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    if args.command == "serve-ui":
        from .service import build_service
        from .web_server import run_web_server

        service = build_service(
            store_root=args.root,
            config_path=args.config,
        )
        return run_web_server(
            service,
            host=args.host,
            port=args.port,
            static_dir=args.static_dir,
        )

    config = load_config(args.config)
    store = DeckStore(args.root) if args.root else DeckStore.from_config(config)

    if args.command == "generate":
        deck, path = generate_deck(
            args.lesson,
            config=config,
            store=store,
            deck_path=args.out,
            deck_id=args.deck_id,
        )
        payload = _deck_summary(deck, path)
        if args.json:
            _print_json(payload)
        else:
            print(f"Deck: {deck['deck_id']}")
            print(
                f"Lesson: {deck['lesson']['title']} "
                f"({deck['lesson']['subject']}), {deck['lesson']['page_count']} pages"
            )
            summary = deck["summary"]
            print(
                "Candidates: {candidate_count}; accepted: {accepted_count}; "
                "rejected: {rejected_count}; duplicates: {duplicate_count}".format(**summary)
            )
            print(f"Quality: {deck['quality_status']}")
            _print_cards(deck["cards"])
            if deck["rejected_candidates"]:
                print("Rejected candidates:")
                for candidate in deck["rejected_candidates"]:
                    reasons = "; ".join(candidate.get("reasons", []))
                    print(
                        f"  {candidate.get('candidate_id')} "
                        f"(page {candidate.get('page')}): {reasons}"
                    )
            print(f"Saved: {path}")
        return 0

    if args.command == "show":
        deck = store.load_deck(args.deck)
        refresh_grounding(deck, config)
        if args.json:
            _print_json(deck)
        else:
            print(f"Deck: {deck['deck_id']}")
            print(
                f"Lesson: {deck['lesson']['title']} "
                f"({deck['lesson']['subject']}), {deck['lesson']['page_count']} pages"
            )
            review_summary = deck["review_summary"]
            print(
                "Review: pending={pending}; approved={approved}; "
                "rejected={rejected}; overrides={overrides}".format(**review_summary)
            )
            print(f"Quality: {deck['quality_status']}")
            _print_cards(deck["cards"])
            print(f"Deck file: {args.deck}")
        return 0

    if args.command == "review":
        deck, card = review_deck(
            args.deck,
            action=args.action,
            card_id=args.card,
            question=args.question,
            answer=args.answer,
            actor=args.actor,
            note=args.note,
            allow_unsupported=args.allow_unsupported,
            config=config,
            store=store,
        )
        if args.json:
            _print_json(
                {
                    "deck_id": deck["deck_id"],
                    "card": card,
                    "review_summary": deck["review_summary"],
                    "quality_status": deck["quality_status"],
                }
            )
        else:
            print(f"Card: {card['card_id']} [{card['status']}] page {card['page']}")
            print(f"Q: {card['question']}")
            print(f"A: {card['answer']}")
            print(f"Grounded: {'yes' if card['grounding']['grounded'] else 'no'}")
            print(f"Override: {'yes' if card.get('override') else 'no'}")
            review_summary = deck["review_summary"]
            print(
                "Review: pending={pending}; approved={approved}; "
                "rejected={rejected}; overrides={overrides}".format(**review_summary)
            )
        return 0

    if args.command == "export":
        path, deck, count = export_deck(
            args.deck,
            format_name=args.format,
            out_path=args.out,
            status=args.status,
            include_overrides=args.include_overrides,
            config=config,
            store=store,
        )
        if args.json:
            _print_json(
                {
                    "deck_id": deck["deck_id"],
                    "export_path": str(path),
                    "card_count": count,
                    "status": args.status,
                    "include_overrides": args.include_overrides,
                    "quality_status": deck["quality_status"],
                    "review_summary": deck["review_summary"],
                }
            )
        else:
            print(
                f"Exported {count} card(s) with status '{args.status}' "
                f"to {path}"
            )
            print(
                f"Overrides included: {'yes' if args.include_overrides else 'no'}"
            )
        return 0

    if args.command == "failures":
        records = store.read_failures(args.limit)
        if args.json:
            _print_json(
                {
                    "failure_log": str(store.failure_log),
                    "count": len(records),
                    "records": records,
                }
            )
        else:
            print(f"Failure log: {store.failure_log}")
            if not records:
                print("No failure records.")
            for record in records:
                details = []
                if record.get("card_id"):
                    details.append(f"card={record['card_id']}")
                if record.get("candidate_id"):
                    details.append(f"candidate={record['candidate_id']}")
                if record.get("duplicate_of"):
                    details.append(f"duplicate_of={record['duplicate_of']}")
                if record.get("similarity") is not None:
                    details.append(f"similarity={record['similarity']}")
                if record.get("overridden") is not None:
                    details.append(f"overridden={record['overridden']}")
                reasons = "; ".join(record.get("reasons", []))
                suffix = f" - {reasons}" if reasons else ""
                print(
                    f"- {record.get('event')} "
                    f"[{record.get('timestamp_utc')}] "
                    f"{' '.join(details)}{suffix}"
                )
        return 0

    raise AppError(f"Unknown command: {args.command}")


def _deck_summary(deck: dict, path: Path) -> dict:
    return {
        "deck_id": deck["deck_id"],
        "deck_path": str(path),
        "lesson": {
            "title": deck["lesson"]["title"],
            "subject": deck["lesson"]["subject"],
            "page_count": deck["lesson"]["page_count"],
        },
        "summary": deck["summary"],
        "review_summary": deck["review_summary"],
        "quality_status": deck["quality_status"],
        "quality_checks": deck["quality_checks"],
        "cards": [_brief_card(card) for card in deck["cards"]],
        "rejections": [
            {
                "candidate_id": candidate.get("candidate_id"),
                "page": candidate.get("page"),
                "rule": candidate.get("rule"),
                "reasons": candidate.get("reasons", []),
            }
            for candidate in deck["rejected_candidates"]
        ],
        "duplicates": [
            {
                "candidate_id": duplicate.get("candidate_id"),
                "duplicate_of": duplicate.get("duplicate_of"),
                "similarity": duplicate.get("similarity"),
            }
            for duplicate in deck["duplicates"]
        ],
    }


def _brief_card(card: dict) -> dict:
    return {
        "card_id": card["card_id"],
        "question": card["question"],
        "answer": card["answer"],
        "page": card["page"],
        "status": card["status"],
        "override": card.get("override", False),
        "grounded": card["grounding"]["grounded"],
    }


def _print_cards(cards: list[dict]) -> None:
    if not cards:
        print("Cards: none")
        return
    print("Cards:")
    for card in cards:
        override = " override" if card.get("override") else ""
        print(
            f"  {card['card_id']} [{card['status']}]{override} p.{card['page']} "
            f"Q: {_short(card['question'], 100)}"
        )
        print(f"    A: {_short(card['answer'], 120)}")


def _short(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "..."


def _print_json(payload: object) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def _configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass


if __name__ == "__main__":
    raise SystemExit(main())
