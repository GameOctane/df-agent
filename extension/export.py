#!/usr/bin/env python3
"""Write the panel's data file from the learner's notebook and run logs.

Usage: ./extension/export.py        writes extension/panel/data.json
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import notebook  # noqa: E402
import ticker  # noqa: E402

SEASONS = ["Spring", "Summer", "Autumn", "Winter"]


def main():
    book = notebook.load()
    forts, now = [], None
    folders = sorted(notebook.PATH.parent.glob("*-learner"))
    for folder in folders:
        if folder != folders[-1] and not (folder / "result.json").exists():
            continue  # crashed and abandoned
        log = folder / "log.jsonl"
        if not log.exists():
            continue
        rows = [json.loads(line) for line in log.read_text().splitlines() if line.endswith("}")]
        states = [r for r in rows if "population" in r]
        if not states:
            continue
        last, playing = states[-1], not (folder / "result.json").exists()
        forts.append({"number": len(forts) + 1, "alive": last["population"], "dead": len(last["dead"]),
                      "playing": playing})
        now = {"fort": len(forts), "playing": playing,
               "when": f"{SEASONS[min(last['tick'] // 100800, 3)]}, year {last['year']}",
               "alive": last["population"], "dead": len(last["dead"]), "drink": last["drink"],
               "food": last["meals"] + last["raw_food"],
               "news": list(ticker.lines(rows))[-8:][::-1],
               "fallen": [{"name": name, "cause": cause.lower()} for name, cause in last["dead"]]}
    data = {"now": now, "forts": forts,
            "lessons": [{k: item[k] for k in ("fort", "deaths", "text")} for item in book["lessons"]]}
    (HERE / "panel" / "data.json").write_text(json.dumps(data, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
