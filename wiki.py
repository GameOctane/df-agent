"""Looking something up in the Dwarf Fortress wiki, as a player with a browser tab open would.

She asks for a few words; we search the wiki and give back the start of the best page, as the wiki wrote it.
Nothing is chosen for her, nothing is pushed at her: no lookup, no page. The wiki's text is under the GFDL and MIT
licences (https://dwarffortresswiki.org/index.php/Dwarf_Fortress_Wiki:Copyrights), so every page shown is named."""
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://dwarffortresswiki.org/api.php"
WORDS = 260  # about 360 tokens: her prompt has 8192 in all
TIMEOUT = 10
CACHE = Path(__file__).parent / "runs" / "overseer" / "wiki-cache"
LOG = Path(__file__).parent / "runs" / "overseer" / "lookups.jsonl"


def get(**params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": 2})
    request = urllib.request.Request(url, headers={"User-Agent": "df-agent-overseer/1 (a local game-playing experiment)"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.load(response)


def plain(wikitext):
    """Readable text from wiki markup: no templates, tables, links or footnotes."""
    text = wikitext
    for _ in range(6):  # templates nest
        text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"\{\|.*?\|\}", "", text, flags=re.S)
    text = re.sub(r"<ref[^>]*>.*?</ref>|<ref[^>/]*/>|<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\[\[(?:File|Image|Category):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[https?://\S+ ([^\]]*)\]", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("'''", "").replace("''", "")
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^=+\s*(.*?)\s*=+$", r"\1:", line.strip())
        line = re.sub(r"^[:*#]+\s*", "- " if line.startswith(("*", "#")) else "", line)
        if line and not line.startswith(("|", "!", "{", "}")):
            lines.append(line)
    return "\n".join(lines)


def shorten(text, words=WORDS):
    kept, count = [], 0
    for line in text.splitlines():
        n = len(line.split())
        if count and count + n > words:
            break
        kept.append(line)
        count += n
    return "\n".join(kept)


SMALL = {"a", "an", "the", "to", "of", "how", "do", "does", "i", "my", "we", "our", "for", "and", "in", "on", "is",
         "are", "what", "where", "can", "get", "find", "need", "with", "or", "it", "dwarf", "dwarves", "fortress",
         "make", "build", "work", "works", "use", "way", "new", "some", "something", "about", "if", "that", "this"}


def words_of(query):
    words = query.split()
    return [w for w in words if w not in SMALL] or words


def tries(query):
    """The phrase as written, then without small words: what the wiki's own search can take whole."""
    found = [" ".join(query.split()), " ".join(words_of(query))]
    return list(dict.fromkeys(x for x in found if x))


def first_hit(attempts):
    for attempt in attempts:
        found = get(action="query", list="search", srsearch=attempt, srlimit=1)["query"]["search"]
        if found:
            return found[0]["title"]


def page_named(word):
    """A page with exactly this name (the wiki has one for each thing: Well, Still, Kitchen), else None."""
    pages = get(action="query", titles=word[:1].upper() + word[1:], redirects=1)["query"]["pages"]
    return None if not pages or pages[0].get("missing") else pages[0]["title"]


def find_title(query):
    """The wiki's search wants every word on one page, so a long phrase finds nothing. Then, as a player does at a
    search box, try the words one at a time: a page named for one of them, else the best match for one of them."""
    words = words_of(query)
    return (first_hit(tries(query)) or next((t for t in map(page_named, words) if t), None)
            or first_hit(words))


def section(wikitext, name):
    """From the heading of that name on, or the whole page if it has none."""
    words = r"[ _]+".join(map(re.escape, re.split(r"[ _]+", name)))
    at = name and re.search(rf"^=+[ \t]*{words}[ \t]*=+[ \t]*$", wikitext, flags=re.M | re.I)
    return wikitext[at.start():] if at else wikitext


def fetch(query):
    """(title, text) of the page that best matches, or None. Pages are kept on disk once read."""
    query = " ".join(query.split())[:60]
    title = find_title(query)
    if not title:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = CACHE / (re.sub(r"\W+", "_", title) + ".txt")
    if cached.exists():
        return title, cached.read_text()
    found = get(action="query", prop="revisions", rvprop="content", rvslots="main", titles=title,
                redirects=1)["query"]
    wikitext = found["pages"][0]["revisions"][0]["slots"]["main"]["content"]
    # a redirect takes a reader to the other page, at the part it names
    part = next((r["tofragment"] for r in reversed(found.get("redirects", [])) if r.get("tofragment")), "")
    text = shorten(plain(section(wikitext, part)))
    cached.write_text(text)
    return title, text


def lookup(query, day=0):
    """What she reads: the page's name, the start of it, and where it came from. Always a string; never raises."""
    query = " ".join(str(query).split())
    if not query:
        return ""
    try:
        hit = fetch(query)
    except Exception as error:  # no network, a slow wiki: a player would see a page that did not load
        shown = f"You looked up \"{query}\" in the Dwarf Fortress wiki, but the page did not load."
        record(day, query, None, type(error).__name__)
        return shown
    if not hit:
        record(day, query, None, "no page")
        return f"You looked up \"{query}\" in the Dwarf Fortress wiki and found no page."
    title, text = hit
    record(day, query, title, "")
    return "\n".join([f"You looked up \"{query}\" in the Dwarf Fortress wiki. The page \"{title}\" says:", text,
                      "(Dwarf Fortress Wiki, GFDL and MIT licences; the wiki may describe other versions of the game.)"])


def record(day, query, title, problem):
    try:
        with LOG.open("a") as out:
            out.write(json.dumps({"day": day, "query": query, "page": title, "problem": problem}) + "\n")
    except OSError:
        pass
