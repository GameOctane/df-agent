"""A last check on words that reach the stream: viewers' names, and what the model writes.

No word list catches everything; a moderator is still needed. The words are stored rot13 so the
code does not shout them."""
import codecs
import re

# looked for inside any word
ANYWHERE = codecs.decode(
    "avttre avttn snttbg genaal xvxr puvax jrgonpx ergneq uvgyre urvyuvgyre anmv juvgrcbjre "
    "envcvfg crqbcuvy crqb shpx phag juber fyhg cravf intvan qvyqb oybjwbo ubybpnhfg tnfgurwrj "
    "xvyylbhefrys", "rot13").split()
# only as a word of their own: they hide inside ordinary words (grape, raccoon, spice, cucumber)
WHOLE = codecs.decode("snt avt pbba fcvp tbbx qlxr encr phz gvg gvgf pbpx qvpx nff frk xxx xlf", "rot13").split()
LOOKALIKE = str.maketrans("013457@$!|", "oieastasii")


def squeeze(word):
    return re.sub(r"(.)\1+", r"\1", word)


def bad(text, name=False):
    """Whether it should be kept off the stream. name: a username, where words are run together."""
    plain = text.lower()
    for version in (plain, plain.translate(LOOKALIKE)):
        words = re.findall(r"[a-z]+", version)
        if any(w in WHOLE or w.rstrip("s") in WHOLE for w in words):
            return True
        if name:  # underscores and digits do not hide a word, nor do stretched letters
            joined = "".join(words)
            if any(w in joined or (len(squeeze(w)) > 3 and squeeze(w) in squeeze(joined)) for w in ANYWHERE):
                return True
        elif any(w in word for word in words for w in ANYWHERE):
            return True
    return False
