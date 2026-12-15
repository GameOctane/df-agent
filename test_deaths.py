"""A death the game no longer has is marked undone, and is not counted, announced twice or forgotten."""
import deaths
import voice


def main():
    rows = [{"day": 100, "changed": 'x; Unib Oc "Dellbolt", Woodcutter DIED (THIRST)'},
            {"day": 449, "changed": 'y; Lokum Bav "Glidegilt", Stoneworker DIED (HUNGER)'}]
    assert [d[0] for d in deaths.deaths_in(rows)] == ['Unib Oc "Dellbolt"', 'Lokum Bav "Glidegilt"']
    game = ['Unib Oc "Dellbolt", Ghostly Woodcutter']
    gone = deaths.undone(rows, game)
    assert gone == ['Lokum Bav "Glidegilt"'], gone
    rows.append({"day": 449, "undone": gone})
    assert [d[0] for d in deaths.deaths_in(rows)] == ['Unib Oc "Dellbolt"']
    assert deaths.undone(rows, game) == [], "nothing more to undo once it is marked"
    said = voice.lines(rows)
    assert "Lokum Bav did not die after all: the game was reloaded to before it." in said, said
    rows.append({"day": 500, "changed": 'z; Lokum Bav "Glidegilt", Stoneworker DIED (THIRST)'})
    assert [d[0] for d in deaths.deaths_in(rows)] == ['Unib Oc "Dellbolt"', 'Lokum Bav "Glidegilt"'], "dying later counts"
    print("deaths ok")


if __name__ == "__main__":
    main()
