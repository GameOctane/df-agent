"""A rethink is given what a turn is given: food by heading, and what the rules and orders have done."""
import overseer
import rulebook

asked = []


def fake(model, prompt, schema, tokens=180, chat=None):
    asked.append(prompt)
    raise ValueError("not asked for real")


def main():
    overseer.ask = fake
    book = {**rulebook.empty(), "current": 1}
    seen = {"stocks": {k: 0 for k in ("drink", "meals", "raw food", "logs", "seeds", "empty barrels", "beds")},
            "thirsty": 0, "hungry": 0, "options": [], "buildings": {"Still": 16}, "unprepared_fish": 4,
            "named": {"food": [{"heading": "Fish", "names": {"shad": 59}}], "unprepared": {"raw salmon": 4}}}
    snap = {"population": 21, "idle": 17, "dead": [], "threats": [], "unhappy": 0}
    line = "rule when drink is below 5, build still: acted 3 times since day 842. drink 0 -> 0. It is on hold."
    overseer.review("m", book, "a test", seen, snap, [], [], 996, [line])
    assert "Fish: [shad 59]" in asked[0] and "Unprepared fish: 4" in asked[0] and line in asked[0]
    print("review prompt ok")


if __name__ == "__main__":
    main()
