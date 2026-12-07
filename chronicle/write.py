#!/usr/bin/env python3
"""Ask a local model (Ollama) to write highlights from recorded facts.

Usage: ./chronicle/write.py FACTS.txt [MODEL]
"""
import json
import pathlib
import sys
import urllib.request

here = pathlib.Path(__file__).resolve().parent
facts = pathlib.Path(sys.argv[1]).read_text()
model = sys.argv[2] if len(sys.argv) > 2 else "qwen3:8b"
prompt = f"""You are the chronicler of a dwarf fortress.

{(here / "STYLE.md").read_text()}
FACTS (the only things that happened):
{facts}
Write "The Year in Brief": 6 highlights, one or two sentences each. Do not add events, names,
numbers or causes that are not in the facts."""

request = urllib.request.Request(
    "http://127.0.0.1:11434/api/generate",
    json.dumps({"model": model, "prompt": prompt, "stream": False, "think": False,
                "keep_alive": "1m", "options": {"temperature": 0.7, "num_thread": 6}}).encode(),
    {"Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=900) as response:
    reply = json.load(response)
print(reply["response"].strip())
print(f"\n[{model}: {reply['total_duration'] / 1e9:.0f}s total, "
      f"{reply['eval_count'] / (reply['eval_duration'] / 1e9):.1f} tokens/s]", file=sys.stderr)
