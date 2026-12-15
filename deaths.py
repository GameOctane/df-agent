"""Who has died, as the log tells it, checked against the game.

Resuming from a save replays some days and the log keeps both tellings. A death in the first telling that did not
happen in the second is never repeated, so the game must be asked: a row {"undone": [who]} says it did not stand."""


def deaths_in(rows):
    """[(name, cause, day)] in order of death, each dwarf once.

    The later telling of a death wins, and a death marked undone is not counted (unless the dwarf dies again later)."""
    found = {}
    for r in rows:
        for who in r.get("undone", []):
            found.pop(who, None)
        for part in r.get("changed", "").split(";"):
            if " DIED (" in part:
                who = part.strip().split(",")[0]
                found.pop(who, None)
                found[who] = (who, part.rsplit("(", 1)[1].rstrip(") ").lower(), r["day"])
    return list(found.values())


def undone(rows, dead_in_game):
    """The dwarves the log counts as dead that the game, as it stands, says are not. dead_in_game: names, in the
    game's form (the name, a comma, the title)."""
    dead = {name.split(",")[0] for name in dead_in_game}
    # a dwarf killed after leaving the fort's ranks (a mad one, no longer a citizen) is not in the game's list
    return [who for who, cause, _ in deaths_in(rows) if who not in dead and not cause.startswith("killed")]
