#!/usr/bin/env python3
"""Build a page showing the learner's forts and lessons from the run logs.

Usage: ./page.py            writes runs/web/index.html
"""
import html
import json

import notebook
import ticker

ROOT = notebook.PATH.parent.parent


def fort_card(number, folder, book):
    rows = [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines() if line.endswith("}")]
    states = [r for r in rows if "population" in r]
    if not states:
        return ""
    last, done = states[-1], (folder / "result.json").exists()
    start = states[0]["year"] * 403200 + states[0]["tick"]
    points = [((r["year"] * 403200 + r["tick"] - start) / 403200, r["population"], len(r["dead"])) for r in states]
    top = max(30, max(p[1] for p in points), max(p[2] for p in points))

    def line(index, colour):
        path = " ".join(f"{40 + 540 * min(p[0], 1):.0f},{150 - 130 * p[index] / top:.0f}" for p in points)
        return f'<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="3"/>'

    learned = [item["text"] for item in book["lessons"] if item["fort"] == number]
    news = "".join(f"<li>{html.escape(text)}</li>" for text in list(ticker.lines(rows))[-6:])
    return f"""<section><h2>Fort {number} <small>{'finished' if done else 'still playing'}</small></h2>
<p><b>{last['population']}</b> alive, <b>{len(last['dead'])}</b> dead</p>
<svg viewBox="0 0 600 170" role="img" aria-label="Living and dead over one year">
<path d="M40 10V150H580" stroke="#7a5a30" fill="none"/><text x="4" y="24">{top}</text><text x="22" y="154">0</text>
<text x="40" y="168">spring</text><text x="540" y="168">winter</text>{line(1, '#2f6b2f')}{line(2, '#8a1f14')}</svg>
<p class="key"><span style="color:#2f6b2f">&#9632; alive</span> <span style="color:#8a1f14">&#9632; dead</span></p>
{''.join(f'<p class="lesson">Learned: {html.escape(text)}</p>' for text in learned)}
<ul>{news}</ul></section>"""


def main():
    book = notebook.load()
    forts = [f for f in sorted((ROOT / "runs").glob("*-learner")) if (f / "log.jsonl").exists()]
    cards = "".join(fort_card(n, f, book) for n, f in enumerate(forts, 1))
    lessons = "".join(f"<li>{html.escape(item['text'])} <small>(fort {item['fort']}, {item['deaths']} dead)</small></li>"
                      for item in book["lessons"]) or "<li>The notebook is still blank.</li>"
    out = ROOT / "runs" / "web" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>The Overseer's Notebook</title>
<style>
body{{margin:0 auto;max-width:640px;padding:16px;background:#1a130d;color:#3a2410;font:17px/1.4 Georgia,serif}}
h1{{color:#f0c870;text-align:center}}section{{background:#e6d3a3;border:3px double #7a5320;padding:4px 18px;margin:16px 0}}
svg{{width:100%}}svg text{{font:12px Georgia;fill:#3a2410}}.lesson{{color:#7a1f12;font-weight:bold}}.key{{margin:0}}
</style><h1>The Overseer's Notebook</h1><section><h2>Lessons</h2><ul>{lessons}</ul></section>{cards}</html>""")
    print(out)


if __name__ == "__main__":
    main()
