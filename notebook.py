#!/usr/bin/env python3
"""The notebook: lessons a learner keeps between forts. No model involved.

A recorded cause of death teaches a habit, and the next fort starts with it.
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


def load(path=PATH):
    if path.exists():
        return json.loads(path.read_text())
    return {"forts": 0, "lessons": [], "unexplained": []}


def habits(book):
    return {lesson["habit"] for lesson in book["lessons"]}


def learn(book, causes, days):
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
        print(f"No lesson yet for {item['cause']} (fort {item['fort']}, {item['deaths']} dead)")
    for item in book.get("history", []):
        print(f"Fort {item['fort']}: {item['deaths']} deaths in {item['days']} days")


if __name__ == "__main__":
    show(load())
