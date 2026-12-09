#!/usr/bin/env python3
"""Rewrite recorded events as chronicle lines with a local model (Ollama).

Usage: ./chronicle/write.py EVENTS.txt [MODEL]
Each non-empty line of EVENTS.txt is "tone | fact". The model rewrites one fact per call.
A line that adds or drops a name or number is rejected and the plain fact is used.
A name that starts the fact's sentence is not checked.
This catches invented names and counts, not every kind of invention.
"""
import json
import pathlib
import re
import sys
import urllib.request

NUMBERS = ("two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
           "sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty hundred half dozen "
           "north south east west").split()


def claims(text):
    """Names, numbers and directions: the things that must come from the fact."""
    found = {w.lower() for w in re.findall(r"\d+", text)}
    found |= {w for w in re.findall(r"[a-z]+", text.lower()) if w in NUMBERS}
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        words = re.findall(r"[^\W\d_]+", sentence)
        found |= {w.lower() for w in words[1:] if w[0].isupper()}  # skip the sentence's first word
    return found


def ask(model, prompt):
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/generate",
        json.dumps({"model": model, "prompt": prompt, "stream": False, "think": False,
                    "keep_alive": "5m", "options": {"temperature": 0.6, "num_thread": 8, "num_ctx": 8192,
                                                    "num_predict": 80}}).encode(),
        {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.load(response)["response"].strip().strip('"')


def main():
    model = sys.argv[2] if len(sys.argv) > 2 else "qwen3:8b"
    for line in pathlib.Path(sys.argv[1]).read_text().splitlines():
        if "|" not in line:
            continue
        tone, fact = (part.strip() for part in line.split("|", 1))
        text = ask(model, f"Rewrite this event from a dwarf fortress chronicle as one {tone} sentence "
                          f"of at most 25 words. Keep every fact. Add nothing that happened, no names, "
                          f"numbers, places or reasons.\nEvent: {fact}\nSentence:")
        added = claims(text) - claims(fact) - {w.lower() for w in re.findall(r"[^\W\d_]+", fact)}
        dropped = claims(fact) - {w.lower() for w in re.findall(r"\d+|[^\W\d_]+", text)}
        if added or dropped or not text or len(text.split()) > 35:
            print(f"REJECTED (added {sorted(added)}, dropped {sorted(dropped)}): {text}", file=sys.stderr)
            text = fact
        print(f"[{tone}] {text}", flush=True)


if __name__ == "__main__":
    main()
