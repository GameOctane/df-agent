"""A turn after which meals or drink went up is kept as a lesson, and shown beside the refusals."""
import overseer


def main():
    book = {"forts": 1, "lessons": [{"fort": 1, "text": f"'x{i}' was cancelled: no.", "seen": 9 - i} for i in range(9)]}
    before, after = {"stocks": {"meals": 2, "drink": 0}}, {"stocks": {"meals": 5, "drink": 0}}
    overseer.worked(book, 645, ["prepare easy meal", "prepare a raw fish"], before, after)
    assert book["lessons"][-1]["text"] == ("On day 645 you ordered prepare easy meal, prepare a raw fish, "
                                          "and the game then showed meals 2->5.")
    overseer.worked(book, 650, ["render fat"], after, {"stocks": {"meals": 5, "drink": 0}})
    overseer.worked(book, 651, [], before, after)
    assert len([x for x in book["lessons"] if x.get("worked")]) == 1, "nothing rose, or nothing ordered: nothing kept"
    shown = overseer.lessons_for_prompt(book)
    assert any("prepare a raw fish" in t for t in shown), "a good turn is shown even among many refusals"
    for day in range(700, 720):
        overseer.worked(book, day, ["a"], before, after)
    assert len([x for x in book["lessons"] if x.get("worked")]) == overseer.WORKED_KEPT
    print("worked lessons ok")


if __name__ == "__main__":
    main()
