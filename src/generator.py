"""Rule-based flashcard candidate generation."""

from __future__ import annotations

import re

from .text_processing import STOPWORDS, split_sentences, truncate_text

FUNCTION_RE = re.compile(
    r"^The function of (?P<term>.+?) is (?P<answer>.+)$",
    re.IGNORECASE,
)
DEFINITION_RE = re.compile(
    r"^(?P<term>[A-Z][\w'’\-]*(?:\s+[\w'’\-]+){0,6})\s+"
    r"(?P<verb>is|are|means|refers to)\s+(?P<answer>.+)$",
    re.IGNORECASE,
)
REQUIRES_RE = re.compile(
    r"^(?P<term>[A-Z][\w'’\-]*(?:\s+[\w'’\-]+){0,6})\s+(?P<verb>requires|needs|includes|contains|consists of)\s+(?P<answer>.+)$",
    re.IGNORECASE,
)
HAS_RE = re.compile(
    r"^(?P<term>[A-Z][\w'’\-]*(?:\s+[\w'’\-]+){0,6})\s+(?:has|have)\s+(?P<answer>.+)$",
    re.IGNORECASE,
)
DATE_EVENT_RE = re.compile(
    r"^(?P<term>[A-Z][\w'’\-]*(?:\s+[\w'’\-]+){0,8})\s+"
    r"(?P<verb>took place|happened|began|started|ended|occurred)\s+"
    r"(?:in|on)\s+"
    r"(?P<answer>\d{4}|\d{1,2}\s+[A-Za-z]+\s+\d{4}|[A-Za-z]+\s+\d{1,2},?\s+\d{4})"
    r"[.!?]?$",
    re.IGNORECASE,
)
BUILT_DATE_RE = re.compile(
    r"^(?P<term>[A-Z][\w'’\-]*(?:\s+[\w'’\-]+){0,8})\s+was built\s+"
    r"(?:in|around)\s+(?P<answer>\d{3,4}\s*(?:BCE|BC|CE|AD)?)[.!?]?$",
    re.IGNORECASE,
)

PRONOUN_TERMS = {"it", "this", "that", "these", "those", "there", "they", "he", "she"}
VERB_STARTS = {
    "released",
    "stored",
    "located",
    "built",
    "made",
    "used",
    "found",
    "called",
    "known",
    "considered",
    "important",
}
CLOZE_SKIP = {
    "provides",
    "requires",
    "includes",
    "contains",
    "consists",
    "occurs",
    "happens",
    "important",
    "revise",
    "every",
    "around",
    "along",
    "using",
    "found",
    "built",
    "located",
    "stored",
    "released",
    "called",
}
NON_CONTENT_RE = re.compile(
    r"^(?:"
    r"it (?:is|was) (?:important|necessary|essential|useful)\b"
    r"|(?:revise|remember|study|read|complete|check|learn|review)\b"
    r")",
    re.IGNORECASE,
)


def generate_candidates(lesson: dict, config: dict) -> list[dict]:
    max_cards = config["generation"]["max_cards"]
    max_answer = config["generation"]["max_answer_characters"]
    min_answer = config["generation"]["min_answer_characters"]
    candidates: list[dict] = []
    for page in lesson["pages"]:
        sentences = split_sentences(page["text"])
        for sentence in sentences:
            if sentence["is_heading"] or sentence["word_count"] < 4:
                continue
            if NON_CONTENT_RE.match(sentence["text"]):
                continue
            candidate = _candidate_for_sentence(
                sentence["text"],
                page["page"],
                max_answer=max_answer,
                min_answer=min_answer,
            )
            if candidate is None:
                continue
            candidate["candidate_id"] = f"CAND-{len(candidates) + 1:03d}"
            candidate["lesson_title"] = lesson["title"]
            candidates.append(candidate)
            if len(candidates) >= max_cards:
                return candidates
    return candidates


def _candidate_for_sentence(
    sentence: str,
    page: int,
    *,
    max_answer: int,
    min_answer: int,
) -> dict | None:
    for builder in (
        _function_candidate,
        _definition_candidate,
        _date_candidate,
        _built_date_candidate,
        _requires_candidate,
        _has_candidate,
    ):
        candidate = builder(sentence)
        if candidate is None:
            continue
        answer = _clean_answer(candidate["answer"])
        if len(answer) < min_answer or len(answer) > max_answer:
            continue
        candidate["answer"] = answer
        candidate["page"] = page
        candidate["source_excerpt"] = sentence
        return candidate
    return _cloze_candidate(sentence, page, min_answer=min_answer, max_answer=max_answer)


def _function_candidate(sentence: str) -> dict | None:
    match = FUNCTION_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    if not term or not answer:
        return None
    return _make_candidate(f"What is the function of {_question_term(term)}?", answer, "function", term)


def _definition_candidate(sentence: str) -> dict | None:
    match = DEFINITION_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    verb = match.group("verb").casefold()
    if not term or not answer:
        return None
    if verb == "are":
        question = f"What are {_question_term(term)}?"
    elif verb == "means":
        question = f"What does {_question_term(term)} mean?"
    elif verb == "refers to":
        question = f"What does {_question_term(term)} refer to?"
    else:
        question = f"What is {_question_term(term)}?"
    if term.casefold() in PRONOUN_TERMS:
        # Keep the candidate; the validator will reject and record it.
        return _make_candidate(question, answer, "definition", term)
    first_word = answer.split()[0].casefold() if answer.split() else ""
    if first_word in VERB_STARTS or (first_word.endswith("ed") and len(first_word) > 4):
        return None
    if len(answer.split()) < 2 and len(answer) < 12:
        return None
    return _make_candidate(question, answer, "definition", term)


def _date_candidate(sentence: str) -> dict | None:
    match = DATE_EVENT_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    verb = match.group("verb").casefold()
    verb_map = {
        "took place": "take place",
        "happened": "happen",
        "began": "begin",
        "started": "start",
        "ended": "end",
        "occurred": "occur",
    }
    if not term or not answer:
        return None
    return _make_candidate(
        f"When did {_question_term(term)} {verb_map.get(verb, verb)}?",
        answer,
        "date",
        term,
    )


def _built_date_candidate(sentence: str) -> dict | None:
    match = BUILT_DATE_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    if not term or not answer:
        return None
    return _make_candidate(
        f"When was {_question_term(term)} built?",
        answer,
        "date",
        term,
    )


def _requires_candidate(sentence: str) -> dict | None:
    match = REQUIRES_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    verb = match.group("verb").casefold()
    verb_map = {
        "requires": "require",
        "needs": "need",
        "includes": "include",
        "contains": "contain",
        "consists of": "consist of",
    }
    if not term or not answer:
        return None
    question = f"What does {_question_term(term)} {verb_map.get(verb, verb)}?"
    return _make_candidate(question, answer, "list", term)


def _has_candidate(sentence: str) -> dict | None:
    match = HAS_RE.match(sentence)
    if not match:
        return None
    term = _clean_term(match.group("term"))
    answer = _clean_answer(match.group("answer"))
    if not term or not answer:
        return None
    return _make_candidate(f"What does {_question_term(term)} have?", answer, "property", term)


def _cloze_candidate(sentence: str, page: int, *, min_answer: int, max_answer: int) -> dict | None:
    term = _choose_cloze_term(sentence)
    if not term or len(term) < min_answer or len(term) > max_answer:
        return None
    pattern = re.compile(rf"\b{re.escape(term)}\b")
    if not pattern.search(sentence):
        return None
    cloze = pattern.sub("_____", sentence, count=1)
    candidate = _make_candidate(f"Fill in the blank: {cloze}", term, "cloze", term)
    candidate["page"] = page
    candidate["source_excerpt"] = sentence
    return candidate


def _choose_cloze_term(sentence: str) -> str | None:
    tokens = re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", sentence)
    if len(tokens) < 4:
        return None
    # Prefer a year or a proper noun after the first word.
    for index, token in enumerate(tokens):
        if index == 0:
            continue
        if re.fullmatch(r"\d{3,4}", token):
            return token
        if token[0].isupper() and len(token) >= 4:
            return token
    candidates: list[str] = []
    for index, token in enumerate(tokens):
        if index == 0:
            continue
        lower = token.casefold()
        if lower in STOPWORDS or lower in CLOZE_SKIP:
            continue
        if lower.endswith(("ing", "ed", "ly")):
            continue
        if lower.endswith("s") and len(lower) > 3:
            continue
        if len(token) >= 5:
            candidates.append(token)
    if not candidates:
        return None
    return max(candidates, key=len)


def _make_candidate(question: str, answer: str, rule: str, term: str) -> dict:
    return {
        "question": truncate_text(question.strip(), 300),
        "answer": answer.strip(),
        "rule": rule,
        "term": term,
        "page": None,
        "source_excerpt": "",
    }


def _clean_term(term: str) -> str:
    return re.sub(r"\s+", " ", term).strip(" ,;:.")


def _clean_answer(answer: str) -> str:
    return re.sub(r"\s+", " ", answer).strip(" .;:")


def _question_term(term: str) -> str:
    if term.casefold().startswith(("the ", "a ", "an ")):
        return term[0].lower() + term[1:]
    if term and term[0].isupper() and not term.isupper():
        return term[0].lower() + term[1:]
    return term
