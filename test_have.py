"""The count of a building already standing shows beside the choice to build another."""
import overseer


def main():
    assert overseer.have_note({"have": [2, 1]}) == " (you have 2, 1 not built yet)"
    assert overseer.have_note({"have": [16, 0]}) == " (you have 16)"
    assert overseer.have_note({"have": [0, 1]}) == " (1 not built yet)"
    assert overseer.have_note({"have": [0, 0]}) == "" and overseer.have_note({}) == ""
    print("building counts ok")


if __name__ == "__main__":
    main()
