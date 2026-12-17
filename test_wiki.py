"""Wiki lookups: markup becomes plain text, a failed page says so, and a page is shown once, in her next question."""
import overseer
import wiki

SAMPLE = """{{Quality|Masterwork}}{{Building|name=Well|key=m
|purpose=
* Provide clean [[water]]
}}{{av}}
:''Read this first.''

'''Wells''' are [[building]]s that give [[water|clean water]].<ref>x</ref> See [https://example.org a link].

==Placing==
* Needs [[Block]]s
{| class="x"
|-
| cell
|}
Last line."""


def main():
    text = wiki.plain(SAMPLE)
    assert "{{" not in text and "[[" not in text and "'''" not in text and "<ref" not in text and "|" not in text, text
    assert "Wells are buildings that give clean water. See a link." in text, text
    assert "Placing:" in text and "- Needs Blocks" in text and "Last line." in text, text
    long = "\n".join("word " * 40 for _ in range(30))
    assert len(wiki.shorten(long).split()) <= wiki.WORDS
    # a page that will not load is said plainly, and is not an error
    real = wiki.fetch
    wiki.record = lambda *a: None
    wiki.fetch = lambda q: (_ for _ in ()).throw(OSError("offline"))
    assert "did not load" in wiki.lookup("well", 5)
    wiki.fetch = lambda q: None
    assert "found no page" in wiki.lookup("zzzz", 5)
    assert wiki.lookup("   ", 5) == ""
    wiki.fetch = lambda q: ("Well", "A well needs open space below.")
    page = wiki.lookup("well", 5)
    assert 'The page "Well" says:' in page and "needs open space below" in page and "GFDL and MIT" in page
    wiki.fetch = real
    # shown once, in the next question she is asked
    overseer.WIKI["page"] = page
    first = overseer.menu_text(["a", "b"], ["build"])
    assert "needs open space below" in first and "look up" in first
    assert "needs open space below" not in overseer.menu_text(["a", "b"], ["build"]), "shown only once"
    # in a whole turn: she asks to look up, is asked again with the page, then chooses
    seen = {"options": [{"menu": ["build"], "text": "build: well", "cmd": ["build", "well"]},
                        {"menu": ["build"], "text": "build: still", "cmd": ["build", "still"]}],
            "counts": {}, "stocks": {}, "buildings": {}, "rooms": [], "map": "", "situation": [], "farms": []}
    prompts, answers = [], iter([{"why": "what is a well?", "choice": 1, "look_up": "well"},
                                 {"why": "now I know", "choice": 2}])
    wiki.fetch = lambda q: ("Well", "A well needs open space below.")
    real_ask, real_prompt = overseer.ask, overseer.prompt_for
    overseer.ask = lambda model, prompt, schema, tokens=180, chat=None: (prompts.append(prompt), next(answers))[1]
    overseer.prompt_for = lambda *a, **k: "FORT\n" + overseer.menu_text(a[7], a[8], a[-1])
    try:
        index, why = overseer.choose("m", seen, {"population": 3, "idle": 0, "dead": []}, [], [], 1)
    finally:
        overseer.ask, overseer.prompt_for = real_ask, real_prompt
        wiki.fetch = real
    assert index == 1 and why.startswith("now I") and len(prompts) == 2, (index, why, len(prompts))
    assert "needs open space below" not in prompts[0] and "needs open space below" in prompts[1]
    seen["stocks"] = {k: 0 for k in ("drink", "meals", "raw food", "logs")}
    seen["named"] = {}
    asked = overseer.prompt_for({**seen, "cancelled": "Still: needs a barrel"}, {"population": 3, "idle": 0, "dead": []},
                                [], [], 1, None, (), ["a"], [], None, (), (), (), set())
    assert "look_up" in asked and "puzzles you" in asked, "the lookup is mentioned at the top and after a cancellation"
    quiet = overseer.prompt_for({**seen, "cancelled": ""}, {"population": 3, "idle": 0, "dead": []},
                                [], [], 1, None, (), ["a"], [], None, (), (), (), set())
    assert "puzzles you" not in quiet
    for nothing in ("none", "None.", "n/a", "", " ", "No", "nothing", None):
        assert overseer.look_up_words(nothing) == "", nothing
    assert overseer.look_up_words("How to get water?") == "how to get water"
    assert overseer.look_up_words("well requirements") == "well requirements"
    assert len(overseer.look_up_words("x" * 90)) == 40
    assert wiki.tries("how to find water") == ["how to find water", "water"], wiki.tries("how to find water")
    assert wiki.words_of("how to make a well work or find water") == ["well", "water"]
    assert wiki.tries("water") == ["water"]
    pages = {"Well": "A well needs open space below.", "Water source": "Water."}
    asked = []

    def fake(**q):
        asked.append(q.get("srsearch") or q.get("titles"))
        if q.get("list") == "search":  # the wiki's search wants all the words on one page
            word = q["srsearch"]
            return {"query": {"search": [{"title": "Water source"}] if word == "water" else []}}
        if "titles" in q and "prop" not in q:
            return {"query": {"pages": [{"title": q["titles"]} if q["titles"] in pages
                                        else {"title": q["titles"], "missing": True}]}}
        return {"query": {"pages": [{"revisions": [{"slots": {"main": {"content": pages[q["titles"]]}}}]}]}}
    real_get = wiki.get
    wiki.get, wiki.CACHE = fake, wiki.CACHE.parent / "wiki-cache-test"
    try:
        assert wiki.fetch("how to make a well work or find water")[0] == "Well", asked
        assert wiki.fetch("water")[0] == "Water source"
        assert wiki.fetch("zzz qqq") is None
    finally:
        wiki.get = real_get
        import shutil; shutil.rmtree(wiki.CACHE, ignore_errors=True)
    # a redirect is followed to the part of the page it names
    def moved(**q):
        if q.get("list") == "search":
            return {"query": {"search": [{"title": "Water source"}]}}
        assert q.get("redirects") == 1, q
        body = "Zones are areas.\n==Water source==\nDwarves drink from it."
        return {"query": {"redirects": [{"from": "Water source", "to": "Zone", "tofragment": "Water source"}],
                          "pages": [{"revisions": [{"slots": {"main": {"content": body}}}]}]}}
    cache = wiki.CACHE
    wiki.get, wiki.CACHE = moved, cache.parent / "wiki-cache-test"
    try:
        assert wiki.fetch("water source")[1] == "Water source:\nDwarves drink from it."
    finally:
        wiki.get, wiki.CACHE = real_get, cache
        shutil.rmtree(cache.parent / "wiki-cache-test", ignore_errors=True)
    print("wiki ok")


if __name__ == "__main__":
    main()
