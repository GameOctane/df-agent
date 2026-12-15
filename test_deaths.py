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
    # a mad dwarf killed after leaving the ranks is not in the game's list, and is not undone
    rows2 = [{"day": 5, "changed": 'q; Rovod "Woundlulls", Peasant DIED (killed)'}]
    assert deaths.undone(rows2, []) == [] and [d[0] for d in deaths.deaths_in(rows2)] == ['Rovod "Woundlulls"']
    print("deaths ok")


if __name__ == "__main__":
    main()
