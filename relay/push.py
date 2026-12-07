#!/usr/bin/env python3
"""Send the current fort data to the relay every 30 seconds.

Environment: RELAY_URL (https://...), PUSH_TOKEN (or the file ~/.df-relay-token).
"""
import os
import pathlib
import subprocess
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    url, token = os.environ["RELAY_URL"].rstrip("/"), (os.environ.get("PUSH_TOKEN")
                                               or (pathlib.Path.home() / ".df-relay-token").read_text().strip())
    if not url.startswith(("https://", "http://127.0.0.1")):
        raise SystemExit("RELAY_URL must be https, or the token would travel unprotected")
    while True:
        try:
            subprocess.run([str(ROOT / "extension" / "export.py")], check=True)
            body = (ROOT / "extension" / "panel" / "data.json").read_bytes()
            urllib.request.urlopen(urllib.request.Request(
                url + "/push", body, {"Authorization": f"Bearer {token}"}), timeout=20)
        except Exception as error:  # keep trying; the game must not care
            print("push failed:", error, flush=True)
        if os.environ.get("ONCE"):
            break
        time.sleep(30)
