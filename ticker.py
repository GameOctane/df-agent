#!/usr/bin/env python3
"""Turn a run's log into short ticker lines. No model involved.

Usage: ./ticker.py runs/<run>/log.jsonl
"""
import json
import sys

SEASONS = ["Spring", "Summer", "Autumn", "Winter"]


def lines(rows):
    previous, dead, done, season, brewed = None, set(), set(), None, 0
    for row in rows:
        when = (row["year"], row["tick"] // 100800)
        if "population" not in row:
            continue
        if when != season:
            if brewed:
                yield f"🍺 Brewing ordered {brewed} time{'' if brewed == 1 else 's'} last season"
                brewed = 0
            season = when
            yield f"📅 {SEASONS[when[1]]} of year {when[0]}: {row['population']} dwarves, {row['drink']} drink"
        for action in row.get("actions", []):
            name, result = action[0], str(action[-1])
            brewed += name == "brew" and "added" in result
            if name == "farm" and result == "farm ready" and "farm" not in done:
                done.add("farm")
                yield "🌱 The farm is ready"
        if previous:
            more = row["population"] - previous["population"] + len(row["dead"]) - len(previous["dead"])
            if more > 0:
                yield f"🚶 {more} new {'dwarf joins' if more == 1 else 'dwarves join'} the fort"
            for stock, label in (("drink", "drink"), ("food", "food")):
                now = row["drink"] if stock == "drink" else row["meals"] + row["raw_food"]
                before = previous["drink"] if stock == "drink" else previous["meals"] + previous["raw_food"]
                if now == 0 and before > 0:
                    yield f"⚠️ The {label} has run out"
        for name, cause in row["dead"]:
            if name not in dead:
                dead.add(name)
                yield f"⚰️ {name} has died ({cause.lower()})"
        if row["threats"] and not (previous and previous["threats"]):
            yield f"⚔️ Enemies sighted: {row['threats']}"
        previous = row


if __name__ == "__main__":
    with open(sys.argv[1]) as log:
        for line in lines(json.loads(text) for text in log):
            print(line)
