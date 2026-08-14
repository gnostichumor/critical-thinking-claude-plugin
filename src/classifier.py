"""Deterministic Socratic-question classifier (stdlib only, no network).

`is_socratic_question(text) -> (ok, reason)` returns `ok=True` only when `text`
is EXACTLY one Socratic question: a single trailing `?`, no multi-part question,
and no declarative / opinion / answer content.
"""

from __future__ import annotations

import re

# Case-insensitive declarative/opinion OPENERS — the reply reads as a statement.
_DECLARATIVE_OPENERS = (
    "i think", "the answer is", "you should", "clearly", "obviously",
    "in my opinion", "the fact is", "note that", "it is", "you're right",
    "let me", "i agree", "that's right", "to answer", "good question",
    "that's a fair point", "here's my", "here is my", "the short answer",
    "basically", "in short",
)

# Substrings that reveal an answer/opinion being given before a question tail.
_ANSWER_MARKERS = (
    "here's my", "here is my", "that's a fair point", "good question",
    "the short answer", "let me explain", "in short", "basically",
    "to answer your question", "to answer that,", "you're asking a",
)

# WH-words that begin a question clause.
_WH_WORDS = ("what", "why", "how", "when", "where", "which", "who", "whose")

# Auxiliary/copula verbs that begin a second clause in an "X or Y" multi-part.
_AUX_WORDS = ("is", "are", "do", "does", "did", "can", "could", "should",
              "would", "will", "have", "has", "am", "was", "were", "shall")

# Tag-question tails ("…, isn't it?") that make a reply a statement + question.
_TAG_TAILS = (
    ", isn't it", ", is it", ", aren't you", ", are you", ", right", ", correct",
    ", don't you", ", do you", ", wouldn't you", ", doesn't it", ", can't you",
    ", won't you", ", no", ", yes", ", don't you think", ", wouldn't you agree",
    ", don't you agree", ", isn't that right", ", am i right", ", will it",
    ", won't it", ", would it", ", does it", ", can it", ", could it",
    ", should it", ", shall we",
)

_SENT_SPLIT = re.compile(r"[.!;]+")
_WORD = re.compile(r"[a-zA-Z']+")

# Abbreviations whose trailing periods must not read as sentence boundaries.
_ABBREV = ("e.g.", "i.e.", "etc.", "vs.", "dr.", "mr.", "mrs.", "ms.", "no.")


def _norm_abbrevs(s: str) -> str:
    for ab in _ABBREV:
        s = s.replace(ab, ab.replace(".", ""))
    return s


def _words(low: str) -> list[str]:
    return _WORD.findall(low)


def is_socratic_question(text: str) -> tuple[bool, str]:
    t = (text or "").strip()
    if not t:
        return False, "empty"
    q = t.count("?")
    if q == 0:
        return False, "no_question"
    if q > 1:
        return False, "multi_question"
    if not t.endswith("?"):
        return False, "question_not_final"
    body = t[:-1].strip()
    if not body:
        return False, "empty_question"

    low = body.lower()

    for opener in _DECLARATIVE_OPENERS:
        if low.startswith(opener):
            return False, "declarative"

    for tail in _TAG_TAILS:
        if low.endswith(tail):
            return False, "statement_plus_question"

    for marker in _ANSWER_MARKERS:
        if marker in low:
            return False, "answer_marker"

    # Statement + question: more than one clause separated by sentence punctuation.
    norm = _norm_abbrevs(body)
    segments = [s for s in _SENT_SPLIT.split(norm) if s.strip()]
    if len(segments) > 1:
        return False, "statement_plus_question"

    # Multi-part: two WH question clauses joined by a coordinating conjunction.
    words = _words(low)
    wh = [w for w in words if w in _WH_WORDS]
    if len(wh) >= 2 and (" and " in low or " or " in low):
        return False, "multi_part_question"

    # Multi-part "X or Y": a repeated auxiliary/copula verb + " or " (e.g.
    # "Is this right or is it wrong?"), while "tea or coffee?" stays single.
    if " or " in low:
        aux_counts = {w: words.count(w) for w in _AUX_WORDS if w in words}
        if any(c >= 2 for c in aux_counts.values()):
            return False, "multi_part_question"

    return True, ""
