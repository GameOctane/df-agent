"""The game's tutorial passages show in the menu where the game shows them, and nowhere else."""
import overseer
import tutorial


def main():
    build = overseer.menu_text(["workshops", "furniture"], ["build"])
    assert "Workshops -> Farming -> Fishery." in build and "Trade Depot" not in build
    farming = overseer.menu_text(["farmer", "fishery"], ["build", "workshops", "farming"])
    assert "The game's tutorial says:" in farming
    assert "Remember, your workers do not eat raw fish!" in farming
    assert "Workshops -> Farming -> Fishery." in farming
    top = overseer.menu_text(["dig", "build"], [])
    assert "shelter, drink, and food" in top and "Fishery" not in top
    told = set()
    first = overseer.menu_text(["a"], ["build"], told)
    again = overseer.menu_text(["a"], ["build", "workshops", "farming"], told)
    assert "Fishery" in first and "Fishery" not in again, "a passage is shown once in a conversation"
    plain = overseer.menu_text(["a", "b"], ["creatures"])
    assert "tutorial" not in plain
    assert all("[C:" not in text for _, text in tutorial.TIPS)
    machines = overseer.menu_text(["well"], ["build", "machines and fluids"])
    assert "Mechanisms made at the Mechanic's Shop, using Workshops -> Mechanic." in machines
    labor = overseer.menu_text(["miners: add one more"], ["labor", "work details"])
    assert "they are the only way to assign certain tasks like mining" in labor
    assert "The woodcutter requires an axe." in overseer.menu_text(["fell 5 trees for wood"], ["chop trees"])
    assert "essential building material" in overseer.menu_text(["dig a room"], ["dig"])
    print("tutorial tips ok")


if __name__ == "__main__":
    main()
