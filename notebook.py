#!/usr/bin/env python3
"""The notebook: lessons a learner keeps between forts. No model involved.

A death, or a near miss, teaches a habit, and the next fort starts with it. Mistakes it has no
remedy for yet are written down too.
Usage: ./notebook.py            show the notebook
"""
import json
import pathlib

PATH = pathlib.Path(__file__).resolve().parent / "runs" / "notebook.json"

# cause of death -> (habit it teaches, the lesson as written)
LESSONS = {
    "HUNGER": ("food", "Dwarves starved. Dig a farm and gather plants from the first week."),
    "THIRST": ("drink", "Dwarves died of thirst. Build a still and keep brewing."),
}


# near misses: nobody need die for it to be a mistake
DRY_DAYS, HUNGRY_DAYS = 56, 28
NEAR_MISSES = {
    "drink": "The drink ran dry for {days} days. Build a still and keep brewing.",
    "food": "The food ran out for {days} days. Dig a farm and gather plants from the first week.",
}


def load(path=PATH):
    if path.exists():
        return json.loads(path.read_text())
    return {"forts": 0, "lessons": [], "unexplained": []}


def habits(book):
    return {lesson["habit"] for lesson in book["lessons"]}


def learn(book, causes, days, dry_days=0, hungry_days=0, unhappy=0, complaints=None):
    """Add what one finished fort taught. causes: one cause per dead dwarf."""
    book["forts"] += 1
    new = []
    for cause in sorted(set(causes)):
        count = causes.count(cause)
        if cause not in LESSONS:
            book["unexplained"].append({"fort": book["forts"], "cause": cause, "deaths": count})
            continue
        habit, text = LESSONS[cause]
        if habit not in habits(book):
            lesson = {"fort": book["forts"], "habit": habit, "cause": cause, "deaths": count, "text": text}
            book["lessons"].append(lesson)
            new.append(lesson)
    for habit, length, limit in (("drink", dry_days, DRY_DAYS), ("food", hungry_days, HUNGRY_DAYS)):
        if length >= limit and habit not in habits(book):
            lesson = {"fort": book["forts"], "habit": habit, "cause": "NEAR MISS", "deaths": 0,
                      "text": NEAR_MISSES[habit].format(days=length)}
            book["lessons"].append(lesson)
            new.append(lesson)
    if unhappy >= 2:
        book["unexplained"].append({"fort": book["forts"], "cause": "unhappy dwarves", "deaths": 0, "count": unhappy})
    for want, count in sorted((complaints or {}).items()):
        book["unexplained"].append({"fort": book["forts"], "cause": f"dwarves wanting {want}", "deaths": 0,
                                    "count": count})
    book.setdefault("history", []).append({"fort": book["forts"], "days": days, "deaths": len(causes)})
    return new


def save(book, path=PATH):
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(book, indent=1) + "\n")


def show(book):
    print(f"Forts so far: {book['forts']}")
    for number, lesson in enumerate(book["lessons"], 1):
        print(f"Lesson {number} (fort {lesson['fort']}, {lesson['deaths']} dead): {lesson['text']}")
    for item in book["unexplained"]:
        harm = f"{item['count']} dwarves" if "count" in item else f"{item['deaths']} dead"
        print(f"No remedy yet for {item['cause']} (fort {item['fort']}, {harm})")
    for item in book.get("history", []):
        print(f"Fort {item['fort']}: {item['deaths']} deaths in {item['days']} days")


if __name__ == "__main__":
    show(load())
