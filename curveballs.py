#!/usr/bin/env python3
"""Let Twitch Channel Points send curve balls into the running fort.

./curveballs.py login CLIENT_ID   approve the app (public client; no secret needed)
./curveballs.py setup             create the rewards, switched OFF
./curveballs.py listen            carry out redemptions; refund the ones that can't happen
./curveballs.py enable [NAME...]  switch rewards on for viewers (no names: all)
./curveballs.py disable [NAME...] switch them off (no names: all)

Polls Twitch, so nothing connects in to this machine. Only rewards this app created are touched.
Tokens are kept in ~/.df-twitch.json, readable by you only.
"""
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import clean
import fort

STORE = pathlib.Path.home() / ".df-twitch.json"
SCOPE = "channel:manage:redemptions user:write:chat"
# Chat announcements. {who} is the viewer; {what} is the animal or job the game reported.
SAY = {
    "rain": "🌧 {who} made it rain over the fort.",
    "snow": "❄ {who} made it snow on the fort.",
    "cats": "🐈 {who} caused a catsplosion.",
    "adopt": "🐾 {who} adopted a fort animal: {what}. Long may it live.",
    "namedwarf": "🧔 A dwarf now answers to {who}: {what}. Keep them alive.",
    "revive": "💫 {who} has brought their own back from the dead!",
    "babies": "👶 {who} started a baby boom.",
    "speed": "☕ {who} served dwarven espresso. Watch them go.",
    "legends": "⚡ {who} bought the blessing of Armok. Every dwarf is legendary.",
    "caravan": "🛒 {who} sent traders to the fort.",
    "migrants": "🚶 {who} sent more mouths to feed.",
    "mood": "🔮 {who} possessed a dwarf.",
    "rot": "🍄 {who} sent The Rot. The food is crumbling!",
}
REFUSALS = {"no migrants until a first wave has come", "someone is already in a mood",
            "no dwarf could be struck", "nobody left to name", "nothing of yours has died"}
REWARDS = {  # curve ball -> (title, cost, cooldown seconds, description)
    "rain": ("Dwarf Fortress: Make it rain", 200, 300, "Change the weather over the fort."),
    "snow": ("Dwarf Fortress: Let it snow", 200, 300, "Bring snow to the fort."),
    "cats": ("Dwarf Fortress: Catsplosion", 1000, 1800, "More cats. Many more cats."),
    "adopt": ("Dwarf Fortress: Adopt an animal", 500, 60, "A fort animal gets your name. Ducks first."),
    "namedwarf": ("Dwarf Fortress: Name a dwarf", 1000, 60, "A dwarf takes your name. Keep them alive."),
    "revive": ("Dwarf Fortress: Back from the dead", 8000, 600, "Raise your own named dwarf or animal."),
    "babies": ("Dwarf Fortress: Baby boom", 5000, 3600, "Babies. Many babies."),
    "speed": ("Dwarf Fortress: Dwarven espresso", 2000, 900, "Superfast dwarves for a few minutes."),
    "legends": ("Dwarf Fortress: Armok's blessing", 25000, 14400, "Every dwarf becomes legendary at everything. Forever."),
    "caravan": ("Dwarf Fortress: Send traders", 1500, 1800, "Call a caravan to the fort."),
    "migrants": ("Dwarf Fortress: More mouths", 3000, 1800, "Send migrants. Can they be fed?"),
    "mood": ("Dwarf Fortress: Possess a dwarf", 4000, 3600, "A strange mood strikes a dwarf."),
    "rot": ("Dwarf Fortress: The Rot", 10000, 7200, "The fort's food crumbles to dust."),
}


def web(url, form=None, body=None, headers=None, method=None):
    data = urllib.parse.urlencode(form).encode() if form else json.dumps(body).encode() if body else None
    headers = dict(headers or {}, **({"Content-Type": "application/json"} if body else {}))
    with urllib.request.urlopen(urllib.request.Request(url, data, headers, method=method), timeout=20) as reply:
        text = reply.read()
    return json.loads(text) if text else {}


def save(config):
    with os.fdopen(os.open(STORE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        json.dump(config, out)


def login(client_id):
    start = web("https://id.twitch.tv/oauth2/device", {"client_id": client_id, "scopes": SCOPE})
    print(f"Open {start['verification_uri']} signed in as your channel, and check the code is {start['user_code']}")
    deadline = time.time() + start["expires_in"]
    while time.time() < deadline:
        time.sleep(start.get("interval", 5))
        try:
            token = web("https://id.twitch.tv/oauth2/token", {
                "client_id": client_id, "scopes": SCOPE, "device_code": start["device_code"],
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
        except urllib.error.HTTPError as error:
            if error.code == 400:
                continue  # not approved yet
            raise
        who = web("https://id.twitch.tv/oauth2/validate", headers={"Authorization": f"OAuth {token['access_token']}"})
        save({"client_id": client_id, "access": token["access_token"], "refresh": token["refresh_token"],
              "channel": who["user_id"]})
        print("Approved for", who["login"])
        return
    raise SystemExit("the code expired; run login again")


def helix(config, method, path, query, body=None):
    url = f"https://api.twitch.tv/helix/channel_points/{path}?" + urllib.parse.urlencode(query)
    for attempt in (1, 2):
        try:
            return web(url, body=body, method=method, headers={
                "Client-Id": config["client_id"], "Authorization": f"Bearer {config['access']}"})
        except urllib.error.HTTPError as error:
            if error.code != 401 or attempt == 2:
                raise
            token = web("https://id.twitch.tv/oauth2/token", {
                "client_id": config["client_id"], "grant_type": "refresh_token",
                "refresh_token": config["refresh"]})
            config.update(access=token["access_token"], refresh=token["refresh_token"])
            save(config)  # a public client's refresh token works only once


def ours(config):
    """Rewards this app made, by curve ball name."""
    found = helix(config, "GET", "custom_rewards",
                  {"broadcaster_id": config["channel"], "only_manageable_rewards": "true"})["data"]
    titles = {spec[0]: name for name, spec in REWARDS.items()}
    return {titles[r["title"]]: r["id"] for r in found if r["title"] in titles}


def setup(config):
    have = ours(config)
    for name, (title, cost, cooldown, prompt) in REWARDS.items():
        if name not in have:
            helix(config, "POST", "custom_rewards", {"broadcaster_id": config["channel"]}, {
                "title": title, "cost": cost, "prompt": prompt, "is_enabled": False,
                "is_global_cooldown_enabled": True, "global_cooldown_seconds": cooldown})
            print("created (off):", title, cost)


def switch(config, on, names):
    """Turn rewards on or off for viewers, by curve ball name."""
    have = ours(config)
    unknown = [n for n in names if n not in have]
    if unknown:
        raise SystemExit(f"no such reward: {', '.join(unknown)}. Names: {', '.join(REWARDS)}")
    for name in names or have:
        helix(config, "PATCH", "custom_rewards", {"broadcaster_id": config["channel"], "id": have[name]},
              {"is_enabled": on})
        print(("on: " if on else "off: ") + REWARDS[name][0])


def announcement(name, viewer, status, why):
    if status == "CANCELED":
        # `why` can be a technical error; only the game's own short reasons are shown
        reason = f" ({why})" if why in REFUSALS else ""
        return f"↩ @{viewer} that couldn't happen{reason}. Your points are refunded."
    what = why.split("', ", 1)[-1] if name in ("adopt", "namedwarf") else ""
    return SAY[name].format(who=viewer, what=what)


def say(config, text):
    """Post in chat as the channel. A failure here never affects the redemption."""
    try:
        web("https://api.twitch.tv/helix/chat/messages", body={
            "broadcaster_id": config["channel"], "sender_id": config["channel"], "message": text[:500]},
            headers={"Client-Id": config["client_id"], "Authorization": f"Bearer {config['access']}"})
    except Exception as error:
        print("chat failed:", error, flush=True)


GIFTS = pathlib.Path(__file__).resolve().parent / "runs" / "overseer" / "gifts.jsonl"
NAMING = ("adopt", "namedwarf")  # these put the viewer's name in the game
REFUSED = "that name cannot be shown on stream"


def handle(name, redemptions, act):
    """Try each redemption in the game. Returns (id, FULFILLED or CANCELED which refunds, why)."""
    for redemption, viewer in redemptions:
        if name in NAMING and clean.bad(viewer, name=True):
            yield redemption, "CANCELED", REFUSED
            continue
        try:
            result = act("curve", name, viewer)
        except Exception as error:  # no game running, for instance
            result = {"ok": False, "message": str(error)}
        yield redemption, "FULFILLED" if result["ok"] else "CANCELED", result["message"]


def remember(name):
    """So the fort's story can say what viewers sent: a long run may have had help, or hindrance."""
    GIFTS.parent.mkdir(parents=True, exist_ok=True)
    with GIFTS.open("a") as out:
        out.write(json.dumps({"at": time.time(), "gift": name}) + "\n")


def listen(config):
    rewards = ours(config)
    if not rewards:
        raise SystemExit("no rewards yet; run setup")
    print("listening for", ", ".join(rewards), flush=True)
    while True:
        for name, reward in rewards.items():
            try:
                query = {"broadcaster_id": config["channel"], "reward_id": reward}
                waiting = helix(config, "GET", "custom_rewards/redemptions",
                                dict(query, status="UNFULFILLED", first=5))["data"]
                viewers = {r["id"]: r["user_login"] for r in waiting}
                for redemption, status, why in handle(name, viewers.items(), fort.act):
                    helix(config, "PATCH", "custom_rewards/redemptions", dict(query, id=redemption),
                          {"status": status})
                    print(name, status, why, flush=True)
                    if status == "FULFILLED":
                        remember(name)
                    if why != REFUSED:  # saying who would put the name in chat
                        say(config, announcement(name, viewers[redemption], status, why))
            except Exception as error:
                print("twitch error:", error, flush=True)
        time.sleep(15)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "login" and len(sys.argv) == 3:
        login(sys.argv[2])
    elif command in ("setup", "listen", "enable", "disable"):
        if not STORE.exists():
            raise SystemExit("run login first")
        config = json.loads(STORE.read_text())
        if command in ("enable", "disable"):
            switch(config, command == "enable", sys.argv[2:])
        else:
            {"setup": setup, "listen": listen}[command](config)
    else:
        raise SystemExit(__doc__)
