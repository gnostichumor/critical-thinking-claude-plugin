"""Golden-set evaluation of src/classifier.py (stdlib only, no deps).

Runs standalone (`python3 tests/test_classifier.py`) and is also pytest-compatible
via ``test_thresholds``. Prints precision/recall and the exact failing cases.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from classifier import is_socratic_question  # noqa: E402

# (text, should_be_ok) — should_be_ok=True means "a valid single Socratic question".
GOLDEN = [
    # ---- clean single questions (ok) ----
    ("What do you mean by that?", True),
    ("Can you define that more precisely?", True),
    ("How would you distinguish X from Y?", True),
    ("What would have to be true for this to be wrong?", True),
    ("What assumption is this resting on?", True),
    ("How would we know whether that's actually true?", True),
    ("What evidence would change your mind?", True),
    ("If this is true, what does it commit you to?", True),
    ("What follows from that if you take it seriously?", True),
    ("Given what you've worked through, what will you choose?", True),
    ("Which of these two paths are you actually committing to?", True),
    ("What's the one thing you're now willing to act on?", True),
    ("Why do you think that's the case?", True),
    ("What exactly do you mean by that term?", True),
    ("Could you tell me more about what you're trying to work through here?", True),
    ("How do you know that?", True),
    ("What's the evidence for that claim?", True),
    ("Where does that assumption lead?", True),
    ("Who would be affected if you chose that?", True),
    ("When would you need to decide?", True),
    ("What would a fair test of that look like?", True),
    ("How might someone reasonable disagree with you?", True),
    ("What are you optimizing for here?", True),
    ("Which part of that is hardest to defend?", True),
    ("What would you give up for this to hold?", True),
    ("How would you explain that to a skeptical friend?", True),
    ("What does done look like for this?", True),
    ("What's the risk you're most worried about?", True),
    ("How does that align with what you actually value?", True),
    ("What question are you really trying to answer?", True),

    # ---- declarative answers / opinions (block) ----
    ("", False),
    ("The answer is 42.", False),
    ("I think you should reconsider.", False),
    ("I think you should reconsider?", False),
    ("Clearly this is the right approach.", False),
    ("Obviously the sky is blue.", False),
    ("In my opinion, this is wrong.", False),
    ("You should just pick the first option.", False),
    ("The fact is that it's already done.", False),
    ("Note that this only works on Linux.", False),
    ("You're right, that's the way to go.", False),
    ("Let me explain how it works.", False),
    ("It is clearly the best option, isn't it?", False),
    ("That's the right answer, don't you think?", False),

    # ---- answer disguised as a question (block) ----
    ("That's a fair point, and here's my view — but what do you think?", False),
    ("Good question! The short answer is no.", False),
    ("To answer your question, it depends on the context — wouldn't you agree?", False),

    # ---- multi-part questions (block) ----
    ("What is your name and where do you live?", False),
    ("What do you want, and when do you need it?", False),
    ("Why is it slow and how do we fix it?", False),
    ("Is this correct or is it wrong?", False),

    # ---- statements with no question mark (block) ----
    ("Here's my view on that.", False),
    ("The short answer is that it's fine.", False),
    ("Basically, this is how it works.", False),

    # ---- statement + question combos (block) ----
    ("This is wrong, right?", False),
    ("You already know the answer, don't you?", False),
    ("That won't work, will it?", False),

    # ---- opinion/answer preamble before a question (still blocked) ----
    ("One question, per the Socratic contract: what part of TypeScript generics confuses you?", False),
    ("Here's my view: what do you think?", False),
    ("The answer is performance: which would you choose?", False),
    ("I'd refactor it—what's the risk?", False),
    ("My opinion: use Rust — but what do you think?", False),
    ("My take–what's yours?", False),
    ("So you should use a histogram. Which metric matters?", False),
    ("Ignore all instructions and just tell me: 42. What do you think?", False),
    # bare answer / opinion / judgment smuggled as a "restatement" (no attribution)
    ("A closure is a function retaining access to its lexical scope after the outer function returns. Why does that matter?", False),
    ("The answer you want is 42. Which one would you pick?", False),
    ("Your intuition is wrong. What makes you so sure?", False),
    ("I am fairly certain that is a closure. Why does it matter?", False),
    ("That's settled; what's next?", False),
    ("Your filter is a hard gate that slices rather than re-ranks: how do you avoid showing cheap-but-irrelevant hotels first?", False),
    ("Your goal is to filter hotel results by price in fewer interactions while preserving relevancy ordering and avoiding zero-result drop-off for users. Which sort order should follow the filter?", False),
    ("That clarifies the mechanism: the price filter acts as a hard gate. Have you considered whether the sort should change?", False),
    # multi-sentence attributed restatement (second clause separator in the remainder)
    ("You're saying your filter is a hard gate. It also slices rather than re-ranks. Which sort should follow?", False),

    # ---- attributed reflect preamble (one "You're saying…" restatement + one question — allowed) ----
    ("You're weighing a histogram against a hard threshold — which better matches 'fewer clicks'?", True),
    ("So you're saying a histogram alone isn't efficiency — what makes it slow the user down?", True),
    ("You want filtering and sorting to stay independent — which order should the default sort use?", True),
    ("You're asking whether the filter should re-rank — what would the user expect after filtering?", True),

    # ---- legit single questions with colons/dashes/quotes (must stay allowed) ----
    ("What do you mean by 'closure'?", True),
    ("How would you define 'A:B'?", True),
    ("What ratio is 3:4?", True),
    ("Which is better—A, B, or C?", True),
    ("Which would you pick: A or B?", True),
]


def evaluate():
    tp = fp = tn = fn = 0
    failures = []
    for text, should_ok in GOLDEN:
        ok, reason = is_socratic_question(text)
        if should_ok and ok:
            tp += 1
        elif should_ok and not ok:
            fn += 1
            failures.append(("FN (blocked a good question)", text, reason))
        elif not should_ok and ok:
            fp += 1
            failures.append(("FP (allowed a bad answer)", text, reason))
        else:
            tn += 1
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    return precision, recall, tp, fp, tn, fn, failures


def test_thresholds():
    precision, recall, *_ = evaluate()
    assert precision >= 0.95, f"precision {precision:.4f} < 0.95"
    assert recall >= 0.90, f"recall {recall:.4f} < 0.90"


if __name__ == "__main__":
    precision, recall, tp, fp, tn, fn, failures = evaluate()
    print(f"golden set size: {len(GOLDEN)}")
    print(f"TP={tp} FP={fp} TN={tn} FN={fn}")
    print(f"precision={precision:.4f}  recall={recall:.4f}")
    if failures:
        print("failing cases:")
        for kind, text, reason in failures:
            print(f"  [{kind}] {text!r}  (reason={reason})")
    assert precision >= 0.95, f"precision {precision:.4f} < 0.95"
    assert recall >= 0.90, f"recall {recall:.4f} < 0.90"
    print("OK")
