"""Check DSPy's built-in metrics, then show one missed answer reaching an optimized prompt.

Needs ``pip install dspy``. Uses a scripted stand-in model, so there are no API calls.
"""

import dspy
from dspy.evaluate import answer_exact_match
from dspy.evaluate.metrics import F1
from dspy.utils import DummyLM

from evalmutant import check

ANSWERS = [
    ("How much was refunded?", "$12.50"),
    ("How did revenue change?", "-4.2%"),
    ("What is the dose?", "1.5 mg"),
    ("Is the order eligible?", "yes"),
    ("Who wrote Hamlet?", "William Shakespeare"),
    ("What is the return policy?", "Returns are accepted within 30 days"),
]
EXAMPLES = [dspy.Example(question=q, answer=a).with_inputs("question") for q, a in ANSWERS]


def f1(example, pred, trace=None):
    return F1(pred.answer, [example.answer])


def contains(example, pred, trace=None):
    return example.answer.lower() in pred.answer.lower()


def strict(example, pred, trace=None):
    return example.answer.strip().lower() == pred.answer.strip().lower()


def study():
    rows = [
        ("dspy answer_exact_match", check(answer_exact_match, EXAMPLES)),
        ("dspy F1, any score drop", check(f1, EXAMPLES)),
        ("dspy F1, passing at 0.5", check(f1, EXAMPLES, threshold=0.5)),
        ("substring match", check(contains, EXAMPLES)),
        ("case-insensitive equality", check(strict, EXAMPLES)),
    ]
    lines = ["| Metric | Wrong answers caught | Missed changes |", "| --- | ---: | --- |"]
    for name, report in rows:
        missed = {}
        for row in report.missed:
            missed[row["change"]] = missed.get(row["change"], 0) + 1
        detail = ", ".join(f"{k} ({v})" for k, v in sorted(missed.items())) or "none"
        lines.append(f"| {name} | {len(report.caught)}/{len(report.results)} | {detail} |")
    return "\n".join(lines)


def bootstrap(metric):
    """Return the answers an optimizer keeps when the model replies $1250 instead of $12.50."""
    with dspy.context(lm=DummyLM([{"answer": "$1250"}] * 4)):
        program = dspy.BootstrapFewShot(metric=metric, max_labeled_demos=0).compile(
            dspy.Predict("question -> answer"), trainset=EXAMPLES[:1]
        )
    return [demo["answer"] for demo in program.demos]


if __name__ == "__main__":
    print(study())
    print("\nTeaching examples kept when the right answer is $12.50 and the model says $1250:")
    print("  answer_exact_match:", bootstrap(answer_exact_match))
    print("  case-insensitive equality:", bootstrap(strict))
