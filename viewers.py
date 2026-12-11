"""A viewer who names a dwarf keeps their name for the next fort.

keep() notes the names in the running fort; carry() gives them to dwarves in a new one. The file is outside
runs/overseer, so it outlasts a fort, and holds only Twitch logins (what the stream shows already)."""
import json

import fort

FILE = fort.ROOT / "runs" / "viewer-dwarves.json"
MOST = 5  # a few: a new fort has seven dwarves


def known():
    return json.loads(FILE.read_text()) if FILE.exists() else []


def keep():
    """Note any viewer's name a dwarf now bears. Never stops the run."""
    try:
        names = fort.as_list(fort.game("viewers.lua").get("names"))
        have = known()
        new = [n for n in dict.fromkeys(names) if n not in have]
        if new:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            FILE.write_text(json.dumps((have + new)[-MOST:]))
    except Exception as error:
        print(f"        (viewer names not kept: {type(error).__name__})", flush=True)


def carry():
    """Name a dwarf of the new fort after each, as the Channel Points reward does. Never stops the run."""
    for name in known():
        try:
            done = fort.act("curve", "namedwarf", name)
            print(f"        a dwarf answers to {name}: {done.get('message')}", flush=True)
        except Exception as error:
            print(f"        (could not name a dwarf {name}: {type(error).__name__})", flush=True)
