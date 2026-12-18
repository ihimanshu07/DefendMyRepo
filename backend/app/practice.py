"""Practice mode: questions built from templates, with no AI anywhere.

Nothing here invents a score. After the student hands in, they get a checklist
of points to compare their own answer against, clearly labelled as not marked
by AI.
"""

from __future__ import annotations

from typing import Any

from .analyzer import FunctionInfo

# Each template: kind, a question built from the real function, and the points a
# good answer would cover. Difficulty roughly ascends down the list of kinds.
KIND_ORDER = ["design", "trace", "edge_case", "debugging", "change"]


def _trait_templates(info: FunctionInfo) -> list[dict[str, Any]]:
    name = info.name
    start, end = info.line_start, info.line_end
    templates: list[dict[str, Any]] = []

    if "route" in info.traits:
        templates.append({
            "kind": "design",
            "question": f"Why does {name} need to be an endpoint rather than a plain helper? What does the caller send it?",
            "expected": [
                "Names the HTTP method and path from the decorator",
                "Explains what the request carries into the parameters",
                "Says what the endpoint returns to the client",
            ],
        })
        templates.append({
            "kind": "edge_case",
            "question": f"A client calls {name} with a value your code does not expect. What reaches the client, and from which line?",
            "expected": [
                "Points at the validation or error branch by line",
                "Names the status code or error the caller sees",
                "Says what happens if nothing catches the problem",
            ],
        })

    if "async" in info.traits:
        templates.append({
            "kind": "design",
            "question": f"Why is {name} asynchronous? What would change if it ran synchronously instead?",
            "expected": [
                "Says the function waits on I/O, not on the CPU",
                "Explains that awaiting frees the loop for other requests",
                "Notes that a blocking version would hold up everything else",
            ],
        })

    if "loop" in info.traits:
        templates.append({
            "kind": "trace",
            "question": f"Walk through one pass of the loop in {name} (lines {start}-{end}). What changes on each pass, and what stops it?",
            "expected": [
                "Names the variable the loop walks over",
                "Says what is built up or changed each pass",
                "Names the condition or exhaustion that ends the loop",
            ],
        })
        templates.append({
            "kind": "edge_case",
            "question": f"What does {name} return when the thing it loops over is empty?",
            "expected": [
                "Traces the loop body never running",
                "Names the exact value returned in that case",
                "Says whether that value is safe for the caller",
            ],
        })

    if "except" in info.traits:
        templates.append({
            "kind": "debugging",
            "question": f"{name} swallows a real bug in production and the logs look clean. Which lines between {start} and {end} let that happen, and what would you change?",
            "expected": [
                "Finds the except block and what it catches",
                "Explains how a caught error hides the cause",
                "Suggests narrowing it, logging, or re-raising",
            ],
        })

    if "raise" in info.traits:
        templates.append({
            "kind": "trace",
            "question": f"Who is meant to catch what {name} raises, and what happens if nobody does?",
            "expected": [
                "Names the error raised and the condition for it",
                "Says which caller is expected to handle it",
                "Describes what the user sees if it goes uncaught",
            ],
        })

    if "sql" in info.traits:
        templates.append({
            "kind": "edge_case",
            "question": f"Two requests run the query in {name} at the same moment. What can go wrong between lines {start} and {end}?",
            "expected": [
                "Spots that reading and writing are separate steps",
                "Describes the race, lost update, or stale read",
                "Mentions a transaction, lock, or constraint as the fix",
            ],
        })
        templates.append({
            "kind": "change",
            "question": f"The table {name} queries grows to a million rows. What would you change here first?",
            "expected": [
                "Names the column the query filters or joins on",
                "Suggests an index, pagination, or fewer round trips",
                "Says how they would measure the gain",
            ],
        })

    if "recursion" in info.traits:
        templates.append({
            "kind": "edge_case",
            "question": f"What stops {name} calling itself forever, and what input would break that?",
            "expected": [
                "Names the base case and its line",
                "Gives an input that never reaches the base case",
                "Mentions stack depth, or a cycle in the data",
            ],
        })

    if "dict" in info.traits:
        templates.append({
            "kind": "trace",
            "question": f"What are the keys of the dictionary {name} builds, and what does the caller do with them?",
            "expected": [
                "Names the real keys from the code",
                "Says where each value comes from",
                "Explains what a missing key would do to the caller",
            ],
        })

    if info.complexity >= 8:
        templates.append({
            "kind": "change",
            "question": f"{name} has many branches. Which one would you pull out into its own function, and why that one?",
            "expected": [
                "Picks a specific branch by line",
                "Gives a reason: reuse, testing, or readability",
                "Says what the new function would take and return",
            ],
        })

    if info.callers >= 3:
        templates.append({
            "kind": "change",
            "question": f"{name} is called from several places. What would break if you changed what it returns?",
            "expected": [
                "Says what the return value is now",
                "Names the kind of caller that depends on it",
                "Suggests how to make the change safely",
            ],
        })

    return templates


def _generic_templates(info: FunctionInfo) -> list[dict[str, Any]]:
    name = info.name
    start, end = info.line_start, info.line_end
    return [
        {
            "kind": "design",
            "question": f"In your own words, what is {name} responsible for, and why does it live in {info.path}?",
            "expected": [
                "Describes the job in one sentence, not line by line",
                "Says what goes in and what comes out",
                "Explains why it sits in this file",
            ],
        },
        {
            "kind": "trace",
            "question": f"Walk through {name} with one real input. What comes out at line {end}?",
            "expected": [
                "Gives a concrete input, not a vague one",
                "Follows the branches that input takes",
                "States the exact value returned",
            ],
        },
        {
            "kind": "edge_case",
            "question": f"What input would make {name} behave in a way you did not intend?",
            "expected": [
                "Names a specific awkward input",
                "Traces what the code does with it",
                "Says whether that is a bug or acceptable",
            ],
        },
        {
            "kind": "change",
            "question": f"If you came back to {name} in six months, what is the first thing you would change between lines {start} and {end}?",
            "expected": [
                "Names one concrete change, not a general tidy-up",
                "Gives the reason it matters here",
                "Says what could break because of it",
            ],
        },
        {
            "kind": "debugging",
            "question": f"{name} returns the wrong value and you only have the logs. Where would you look first, and what would you print?",
            "expected": [
                "Picks a line or variable to inspect",
                "Explains what that would rule in or out",
                "Describes the next step after that",
            ],
        },
    ]


def build_practice_questions(functions: list[FunctionInfo],
                             count: int = 10) -> list[dict[str, Any]]:
    """One question per function, easier kinds first, no kind twice in a row."""
    pools = [
        (info, _trait_templates(info) + _generic_templates(info))
        for info in functions[:count]
    ]
    # Easier kinds early: order the functions by score ascending so that the
    # simplest code is asked about first.
    pools.sort(key=lambda pair: (pair[0].score, pair[0].path, pair[0].line_start))

    questions: list[dict[str, Any]] = []
    used_counts: dict[str, int] = {kind: 0 for kind in KIND_ORDER}
    last_kind: str | None = None

    for index, (info, templates) in enumerate(pools):
        # Aim at a kind that fits how far through the interview we are, but
        # prefer whichever kind has been asked least, so one trait that every
        # function shares doesn't make every question the same shape.
        target_kind = KIND_ORDER[min(index * len(KIND_ORDER) // max(len(pools), 1),
                                     len(KIND_ORDER) - 1)]

        def rank(template: dict[str, Any]) -> tuple[int, int, int]:
            kind = template["kind"]
            return (
                1 if kind == last_kind else 0,
                used_counts.get(kind, 0),
                0 if kind == target_kind else 1,
            )

        pick = min(templates, key=rank)

        used_counts[pick["kind"]] = used_counts.get(pick["kind"], 0) + 1
        last_kind = pick["kind"]
        questions.append({
            "function_id": info.id,
            "kind": pick["kind"],
            "question": pick["question"],
            "line_start": info.line_start,
            "line_end": info.line_end,
            "expected": list(pick["expected"]),
        })
    return questions


def practice_result(questions: list[dict[str, Any]],
                    answers: list[str]) -> dict[str, Any]:
    """A checklist, not a mark. No score is invented anywhere in this function."""
    items = []
    answered = 0
    for index, question in enumerate(questions):
        answer = answers[index].strip() if index < len(answers) else ""
        if answer:
            answered += 1
        items.append({
            "index": index,
            "question": question["question"],
            "answer": answer,
            "checklist": list(question.get("expected", [])),
            "answered": bool(answer),
        })
    return {
        "mode": "practice",
        "ai_marked": False,
        "total": None,
        "answered": answered,
        "of": len(questions),
        "summary": (
            f"You answered {answered} of {len(questions)} questions. "
            "Nothing here is marked by AI. Read each checklist beside your own "
            "answer and judge honestly whether you made that point."
        ),
        "items": items,
    }
