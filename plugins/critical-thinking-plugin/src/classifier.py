"""Deterministic critical-thinking question classifier (stdlib only, no network).

`is_socratic_question(text) -> (ok, reason)` returns `ok=True` only when `text`
is EXACTLY one question — a single trailing `?`, no multi-part question, and no
declarative / opinion / answer content — optionally preceded by ONE short
*attributed* restatement of the user's claim ("You're saying…", the
reflect-then-probe rule).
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

# Interrogative openers — a clause starting with one of these is a question.
_INTERROGATIVES = {
    "what", "which", "how", "why", "who", "whom", "whose", "when", "where",
    "can", "could", "should", "would", "is", "are", "do", "does", "did",
    "will", "shall", "may", "has", "have", "am", "was", "were",
}
_WORD = re.compile(r"[a-zA-Z']+")

# Abbreviations whose trailing periods must not read as sentence boundaries.
_ABBREV = ("e.g.", "i.e.", "etc.", "vs.", "dr.", "mr.", "mrs.", "ms.", "no.")


def _norm_abbrevs(s: str) -> str:
    for ab in _ABBREV:
        s = s.replace(ab, ab.replace(".", ""))
    return s


def _words(low: str) -> list[str]:
    return _WORD.findall(low)


def _first_word(text: str) -> str:
    """First word, lowercased, with common contractions stripped ('s/'re/'d/…)."""
    m = re.match(r"[a-zA-Z']+", text)
    if not m:
        return ""
    w = m.group(0).lower()
    for suffix in ("'s", "'re", "'ll", "'d", "'ve", "'m"):
        if w.endswith(suffix):
            return w[: -len(suffix)]
    return w


def _is_interrogative(text: str) -> bool:
    return _first_word(text) in _INTERROGATIVES


def _find_preamble_separator(body: str) -> int:
    """Index of the first clause separator (., !, ;, :, —, –) that splits a
    leading clause from the question, or -1. A colon counts only when followed by
    whitespace/end (so "3:4" and "A:B" are not separators); a period between two
    digits ("3.14") is ignored too."""
    n = len(body)
    for i, ch in enumerate(body):
        if ch == ":":
            nxt = body[i + 1] if i + 1 < n else ""
            if nxt and not nxt.isspace():
                continue
            return i
        if ch == ".":
            prev = body[i - 1] if i > 0 else ""
            nxt = body[i + 1] if i + 1 < n else ""
            if prev.isdigit() and nxt.isdigit():
                continue
            return i
        if ch in "!;—–":
            return i
    return -1


# Reflect-preamble allowance: the reply may open with ONE short restatement of
# the user's claim before the single question. Because the gate never sees the
# user's message, it cannot verify a restatement is faithful — so it does NOT
# accept free text (any free-text preamble is just "any short answer + a
# question"). It accepts only an *attributed* restatement: a clause that opens
# with a second-person attribution verb ("You're saying…", "You want…",
# "You're weighing…"). The attribution — not a blocklist — is what keeps the
# preamble from being the tutor's own answer or opinion.
_REFLECT_PREAMBLE_MAX_WORDS = 14

_REFLECT_OPENERS = (
    "you're saying", "you are saying", "you said", "you've said", "you have said",
    "you're claiming", "you're arguing", "you're proposing", "you're asking",
    "you want", "you believe", "you're weighing", "you're aiming", "you're trying",
    "you're working", "you're treating", "you're considering", "you're leaning",
)

# Leading discourse markers that may precede an attribution ("So you're saying…").
_REFLECT_LEADERS = ("so", "okay", "ok", "right", "alright", "and")


def _strip_reflect_leader(low: str) -> str:
    for leader in _REFLECT_LEADERS:
        for suf in (", ", " "):
            pref = leader + suf
            if low.startswith(pref):
                return low[len(pref):]
    return low


def _is_reflect_preamble(preamble: str, remainder: str) -> bool:
    """True iff `preamble` is a legal reflect preamble: short, opens with a
    second-person attribution verb, and is followed by one contiguous question
    (the remainder carries no further clause separator, so an answer can't be
    smuggled between the restatement and the question tail)."""
    if len(_words(preamble)) > _REFLECT_PREAMBLE_MAX_WORDS:
        return False
    low = _strip_reflect_leader(preamble.lower())
    if not any(low.startswith(opener) for opener in _REFLECT_OPENERS):
        return False
    return _find_preamble_separator(remainder) == -1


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

    # Declarative preamble: text before the first clause separator (., !, ;, :,
    # —, –) must be an interrogative fragment, not a statement. A statement
    # followed by a question ("Here's my view: what do you think?") is a
    # declarative preamble, not a single question.
    norm = _norm_abbrevs(body)
    sep = _find_preamble_separator(norm)
    if sep >= 0:
        preamble = norm[:sep].strip()
        if preamble and not _is_interrogative(preamble):
            remainder = norm[sep + 1:].strip()
            if not _is_reflect_preamble(preamble, remainder):
                return False, "declarative_preamble"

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
