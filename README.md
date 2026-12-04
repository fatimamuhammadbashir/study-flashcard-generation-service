# Study Flashcard Generation Service

A rule-based Python service that turns a lesson into question-answer flashcards, checks every answer against the supplied lesson, records the source page, rejects unsupported answers, detects duplicate cards, and gives a teacher the final review and export decision.

This is the Project 4 FIP Beginner capstone. It uses only the Python standard library and does not call a paid API or any external model.

## What It Does

- **Lesson input** - reads validated `.json`, `.txt` or `.md` lessons with page references.
- **Flashcard generator** - extracts definitions, functions, requirements, properties, dates and cloze prompts with deterministic rules.
- **Grounding validator** - requires each answer to appear in the lesson, on the cited page, and inside the quoted source excerpt.
- **Rejection filter** - removes unsupported, generic, pronoun-based or malformed candidates before they reach the deck.
- **Duplicate checker** - compares normalized questions and answers and records duplicates instead of adding them.
- **Teacher review** - approve, reject or edit a card; unsupported edits require an explicit override.
- **Teacher export** - exports approved, grounded cards to CSV, Markdown or JSON with page references.
- **Failure logging** - writes JSONL events for rejected candidates, duplicates and unsupported edit attempts without logging lesson text.
- **Sample data, tests and demo** - includes five sample lessons, 153 automated tests and a runnable end-to-end demonstration.

## Live demo

**Lesson Foundry:** https://fip-lesson-foundry.vercel.app

The deployment is a static Vite build plus one Vercel Python function. Vercel functions use ephemeral `/tmp` storage, so decks and failure records on the live site may reset when a function instance recycles. Use the local browser server for persistent data.

## Browser application (Lesson Foundry)

The React client covers the lesson workshop, saved decks, card review, grounded export, failure log and method page. It has 40 Vitest tests.

```bash
cd frontend
npm install
npm run build
cd ..
python app.py serve-ui
```

Open `http://127.0.0.1:8000`. For frontend development, run `python app.py serve-ui` in one terminal and `npm run dev` in `frontend/` (port 5175); Vite proxies `/api` to port 8000.

## Quick Start

Requires Python 3.10 or newer. The project was verified with Python 3.15.2.

```bash
# From the project folder
python -m unittest discover -s tests -v
python demo.py
```

The demo writes `outputs/demo_transcript.md` and prints the same transcript.

Generate a deck:

```bash
python flashcards.py generate data/lessons/photosynthesis.json
```

Or use the module entry point:

```bash
python -m src.cli generate data/lessons/photosynthesis.json
```

Decks and logs are written under `var/` by default. That directory is ignored by Git.

## Demo

```bash
python demo.py
```

The demo covers:

1. Generating a nine-card photosynthesis deck with page references.
2. Approving cards, rejecting a card and editing a grounded card.
3. Rejecting an unsupported edit and then demonstrating an explicit teacher override.
4. Exporting only approved, grounded cards by default, then exporting with overrides explicitly included.
5. Showing the generation rejection filter and duplicate checker.
6. Generating date cards from a historical text lesson.
7. Reading the failure log and confirming that lesson text is not stored there.

Captured output: [`outputs/demo_transcript.md`](outputs/demo_transcript.md).

## Sample Lessons

| File | Format | Purpose |
| --- | --- | --- |
| `data/lessons/photosynthesis.json` | JSON, 3 pages | Main science demonstration |
| `data/lessons/water_cycle.json` | JSON, 2 pages | Geography definitions and lists |
| `data/lessons/ancient_egypt.txt` | Text with page markers | Historical date cards |
| `data/lessons/grounding_edge_cases.txt` | Text with page markers | Demonstrates the rejection filter |
| `data/lessons/repeated_practice.txt` | Text with page markers | Demonstrates duplicate detection |

### Lesson JSON format

```json
{
  "title": "Photosynthesis",
  "subject": "Science",
  "pages": [
    {
      "page": 1,
      "text": "Photosynthesis is the process by which green plants make food using sunlight."
    }
  ]
}
```

### Text format

Text lessons use page markers:

```text
Lesson Title
--- Page 1 ---
Photosynthesis is the process by which green plants make food using sunlight.
--- Page 2 ---
Chloroplasts are organelles found in plant cells.
```

`[Page 1]` markers are also accepted. A text file without markers becomes page 1 and uses the filename as its title.

## Command Reference

### Generate

```bash
python flashcards.py generate data/lessons/photosynthesis.json
python flashcards.py generate data/lessons/ancient_egypt.txt --deck-id DECK-EGYPT-001
python flashcards.py generate data/lessons/water_cycle.json --json
```

Each run validates the lesson, generates candidates, applies grounding and duplicate filters, saves the deck, and writes failure events.

### Show

```bash
python flashcards.py show var/decks/DECK-20260101-120000-ABC123.json
python flashcards.py show var/decks/DECK-20260101-120000-ABC123.json --json
```

`show` revalidates every card against the lesson snapshot stored in the deck before displaying it.

### Review

```bash
python flashcards.py review <deck.json> --card FC-001 --action approve --actor "Ms. Rahman"
python flashcards.py review <deck.json> --card FC-004 --action reject --note "Too advanced"
python flashcards.py review <deck.json> --card FC-003 --action edit \
  --question "What does photosynthesis require?" \
  --answer "sunlight, water and carbon dioxide"
```

An edit is revalidated. If it is not grounded, the command fails and records the attempt:

```bash
python flashcards.py review <deck.json> --card FC-005 --action edit \
  --question "What are chloroplasts?" \
  --answer "the process that happens inside the moon"
```

A teacher can explicitly override the rejection:

```bash
python flashcards.py review <deck.json> --card FC-005 --action edit \
  --question "What are chloroplasts?" \
  --answer "the process that happens inside the moon" \
  --allow-unsupported \
  --note "Teacher accepts responsibility for this override"
```

Override cards are flagged, make the deck's quality status `needs_attention`, and are excluded from the default export.

### Export

```bash
python flashcards.py export <deck.json> --format csv --out exports/approved.csv
python flashcards.py export <deck.json> --format md --out exports/approved.md
python flashcards.py export <deck.json> --format json --out exports/approved.json
python flashcards.py export <deck.json> --format csv --out exports/all.csv --status all
python flashcards.py export <deck.json> --format csv --out exports/with-overrides.csv --include-overrides
```

Default export rules:

- Status is `approved`.
- The card must still pass a fresh grounding check at export time.
- Teacher overrides are excluded.
- `--include-overrides` includes approved override cards and marks them in the output.

Exports contain `card_id`, `question`, `answer`, `page`, `source_excerpt`, `status` and `override` in CSV. Markdown and JSON include the lesson title, deck id and source excerpts.

### Failures

```bash
python flashcards.py failures
python flashcards.py failures --limit 5 --json
```

## How Grounding Works

Every generated or edited card is checked by `src/validator.py`:

1. The question and answer are non-empty.
2. The cited page exists in the lesson.
3. A source excerpt is present.
4. The answer appears as a whole phrase in the full lesson.
5. The answer appears on the cited page.
6. The answer appears in the quoted source excerpt.
7. The source excerpt appears on the cited page.
8. The question term is not a pronoun such as "it" or "this".
9. The answer is not generic and meets the minimum length.
10. The question and answer are not identical.
11. The answer and question meet their length limits.

Phrase matching uses word boundaries, so an answer such as `cat` is not accepted merely because the lesson contains `category`.

A candidate is accepted only if every check passes. Rejected candidates are retained in the deck's `rejected_candidates` list with reasons, and a summary event is written to the failure log.

### Why page references matter

Each card stores:

- `page` - the lesson page containing the source sentence.
- `source_excerpt` - the exact sentence used to build the card.

The deck also stores a lesson snapshot (`pages` and `full_text`) so teacher edits and exports can be revalidated even if the original lesson file changes later.

## Duplicate Detection

`src/duplicates.py` compares a candidate with already accepted cards using normalized question and answer text. The default threshold is `0.82` in `config.json`.

- An exact duplicate has similarity `1.0`.
- A match at or above the threshold is not added to the deck.
- The duplicate is recorded in `deck["duplicates"]` with the original card id, similarity and reason.
- The failure log records a `duplicate` event.

The duplicate checker is deliberately lexical and conservative. It catches repeated sentences and near-identical wording; it does not attempt semantic deduplication.

## Teacher Review and Overrides

Cards start as `pending`. Review actions are:

| Action | Effect |
| --- | --- |
| `approve` | Marks a grounded card as `approved` |
| `reject` | Marks a card as `rejected` |
| `edit` | Replaces the question and answer, revalidates, and returns the card to `pending` |

Every action appends a timestamped entry to the card's `review_history` and the deck's `review_history`.

An unsupported edit is rejected by default with a `grounding_error`. The attempt is logged. With `--allow-unsupported`, the edit is saved with `override: true`, the validation reasons are retained, and the deck quality status becomes `needs_attention`.

The export layer independently revalidates cards. It never exports an ungrounded card unless it is an explicit teacher override and `--include-overrides` was requested.

## Failure Logging

The JSONL log is written to `var/logs/failures.jsonl` by default. Events include:

- `generation_rejected` - a candidate failed grounding or validation checks.
- `duplicate` - a candidate matched an accepted card.
- `unsupported_edit` - a teacher edit failed grounding; `overridden` shows whether it was saved as an override.

Records contain deck id, candidate or card id, page, rule, reasons and timestamps. They intentionally do **not** contain the lesson text, full source excerpts or full card answers.

## Configuration

`config.json` controls validation and generation limits:

| Key | Purpose |
| --- | --- |
| `input.max_characters` / `min_characters` | Lesson size bounds |
| `input.max_pages` | Maximum page count |
| `input.allowed_extensions` | Accepted lesson file types |
| `generation.max_cards` | Maximum generated candidates |
| `generation.min_answer_characters` / `max_answer_characters` | Answer bounds |
| `generation.duplicate_similarity` | Duplicate threshold |
| `review.statuses` | Required review states |
| `storage.decks_dir` / `failure_log` | Runtime storage paths |

## Project Structure

```text
04-Study-Flashcard-Generation-Service/
  config.json
  flashcards.py                 # Convenience CLI entry point
  demo.py                       # End-to-end demo and transcript writer
  requirements.txt              # Standard library only
  data/
    lessons/                    # Five sample lessons
    sample_edits.json           # Example teacher edit payload
    unsupported_edit.json       # Example unsupported edit
  src/
    config.py                   # Config loading and validation
    lesson_input.py             # JSON/text parsing and page references
    text_processing.py          # Normalization, sentence splitting, similarity
    generator.py                # Rule-based candidate generation
    validator.py                # Grounding checks and rejection filter
    duplicates.py               # Duplicate detection
    deck.py                     # Deck assembly and quality/review state
    review.py                   # Approve, reject, edit and override handling
    storage.py                  # Deck persistence, exports and failure logging
    pipeline.py                 # End-to-end generation, review and export
    cli.py                      # Command line interface
    errors.py                   # Typed application errors
  tests/                        # 153 unittest tests
  outputs/demo_transcript.md    # Captured demo output
```

## Tests

```bash
python -m unittest discover -s tests -v
```

The suite covers:

- Config validation and malformed input.
- JSON and page-marked text lessons.
- Rule-based generation, including date and plural-definition questions.
- Grounding checks, page references and word-boundary phrase matching.
- Duplicate detection and threshold behavior.
- Deck assembly, quality flags and review summaries.
- Approve, reject, edit, unsupported edit and explicit override flows.
- CSV, Markdown and JSON exports, including override exclusion.
- Failure logging and privacy checks.
- CLI success and error paths.
- End-to-end pipeline generation, review and export.

**Current result: 153 tests passed.**

A final sample-data audit processed all five lessons: **30 accepted cards**, **1 rejected candidate**, **2 duplicates**, and **30/30 accepted cards grounded with page references**.

## Design Decisions

### Rule-based instead of an external model

The service is deterministic, inspectable and free to run. Every card can be traced to a rule and a source sentence. This is a better fit for a capstone focused on grounding and validation than an untraceable generative call.

### Lexical grounding, not semantic entailment

The validator proves that an answer is present in the lesson and on the cited page. It does not prove that the question is pedagogically ideal or that the answer is a complete semantic entailment. Teacher review is therefore mandatory before classroom use. This limitation is intentional and visible rather than hidden behind a model confidence score.

### Page references are first-class

Page markers are parsed during ingestion. Cards without a valid page or source excerpt are rejected. This makes every exported card auditable.

### Conservative overrides

A teacher can override a failed edit, but the override is flagged, logged and excluded from the default export. The system does not silently treat an override as grounded.

### Lesson snapshot in each deck

Decks store the lesson pages and full text used at generation time. This allows review and export to revalidate against the same source even if the original file is later edited.

### No lesson text in failure logs

Failure logs are operational records, not content archives. They store ids and reasons so they can be inspected without leaking lesson material or student-adjacent content.

## Limitations

- The generator is English-centric and rule-based; unusual sentence structures may produce no card or a lower-quality cloze prompt.
- Grounding is lexical. It can reject a correct paraphrase and cannot detect a misleading question that quotes a true answer.
- Duplicate detection is lexical and may miss semantic duplicates with different wording.
- The project is a single-user browser and CLI prototype, not a multi-user platform. There is no authentication, database or LMS integration.
- Lesson files are trusted local input after validation. There is no OCR or PDF extraction.
- Teacher overrides require professional judgement and are excluded from default exports for that reason.
- This is an educational capstone, not a high-stakes assessment system.

## Privacy and Repository Hygiene

- No secrets, API keys or `.env` files are required.
- `var/` runtime data, caches, virtual environments and editor files are ignored by `.gitignore`.
- Failure logs intentionally omit lesson text and full answers.
- The project uses only the Python standard library.
