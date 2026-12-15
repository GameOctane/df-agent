"""The chronicle quotes the overseer's decisions word for word, and puts deaths first."""
import sys

sys.path[:0] = ["chronicle", "."]
import saga  # noqa: E402


def main():
    row = lambda day, action, why, first=False: {"day": day, "who": "thought", "action": action, "why": why,
                                                 "ok": True, "first": first}
    rows = [row(700, "brew drink from plant", "I need drink."), row(701, "brew drink from plant", "Again."),
            row(702, "brew drink from plant", "Still no drink."), row(703, "build: still", "A new one.", True),
            row(10, "dig", "Year one.", True)]
    rows.sort(key=lambda r: r["day"])
    text = "\n".join(line for lines in saga.decisions(rows, 3).values() for line in lines)
    assert 'ordered 3 times this season: "Still no drink."' in text and '"A new one."' in text
    assert "Year one." not in text
    facts = saga.first_things(["The fortress ran out of food.", "Asën Avaltobul has grown to become a Rooster.",
                               "Unib Ocîgalåth, Woodcutter has been found dead, dehydrated."])
    assert facts[0].startswith("Unib") and len(facts) == 2
    assert "unib" in saga.proper(facts[0])
    heard = []
    saga.told = lambda model, name, facts, before, people=(): heard.extend(facts) or "A story."
    text = saga.telling("m", "Spring", facts + ["The fortress attracted no migrants this season."], "")
    assert text.startswith("Unib Ocîgalåth, Woodcutter was found dead, dehydrated.\n\nA story.")
    assert not any("Unib" in f for f in heard)
    slip = saga.spelled("Kulet Dodóbûnem and Dodökbûnem saw a kitten.", ["adopted Kulet Dodókbûnem, Weaponsmith."])
    assert slip == "Kulet Dodókbûnem and Dodókbûnem saw a kitten.", slip
    assert saga.telling("m", "Winter", [], "") == "A quiet season."
    print("saga ok")


if __name__ == "__main__":
    main()
