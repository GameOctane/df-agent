"""Food shows under the game's stock headings, and prepared fish is never called raw."""
import outcomes
import overseer

SEEN = {"stocks": {"drink": 0, "meals": 4, "raw food": 188}, "unprepared_fish": 4,
        "named": {"food": [{"heading": "Prepared meals", "names": {"mussel biscuits": 4}},
                           {"heading": "Fish", "names": {"shad": 59, "salmon": 129}}],
                  "unprepared": {"raw salmon": 4}}}


def main():
    text = "\n".join(overseer.food_and_drink(SEEN, None))
    assert "Food: 192  Prepared meals: [mussel biscuits 4]  Fish: [salmon 129, shad 59]" in text, text
    assert "Unprepared fish: 4  [raw salmon 4]" in text and "raw food" not in text
    before = {"stocks": {"raw food": 191}, "buildings": {}, "rooms": []}
    after = {"stocks": {"raw food": 188}, "buildings": {}, "rooms": []}
    said = overseer.changes(before, after, [])
    assert said == "food besides prepared meals 191->188", said
    assert outcomes.CHANGE.findall(said) == [("food besides prepared meals", "191", "188")]
    assert outcomes.STOCK_WORDS["food besides prepared meals"] == "raw food"
    print("food headings ok")


if __name__ == "__main__":
    main()
