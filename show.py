#!/usr/bin/env python3
"""Run the whole show unattended: fort after fort, with the stream staying up between them.

    ./show.py --live              broadcast to Twitch until stopped
    ./show.py SECONDS OUT.mp4     rehearse into a file, then stop

Whatever dies is started again: a fallen fort is followed by a new one, a crash resumes from the last save.
"""
import json
import os
import pathlib
import signal
import subprocess
import sys
import time
import urllib.request

import fort
import overlay
import overseer
import voice

MODEL = "gemma4:12b"
LOG = overseer.HOME / "show.txt"
STUCK_AFTER = 30 * 60  # seconds without a line from the overseer; one decision takes a few minutes
HIGHLIGHTS = overseer.HOME / "highlights.txt"


def quiet_for():
    """Seconds since the overseer last wrote anything."""
    files = [LOG, overseer.THINKING, *overseer.HOME.glob("2*/log.jsonl")]
    return time.time() - max((f.stat().st_mtime for f in files if f.exists()), default=time.time())


def note_highlights(seen, since):
    """Deaths and rule changes, with the time into the stream, to find them in the Twitch recording."""
    lines = voice.lines(overlay.log_rows())
    if len(lines) < seen:  # a new fort
        seen = 0
    for line in lines[seen:]:
        if " has died." in line or " did not die after all" in line or line.startswith(("I am changing", "The fort has fallen")):
            into = int(time.monotonic() - since)
            with HIGHLIGHTS.open("a") as out:
                out.write(f"{time.strftime('%Y-%m-%d %H:%M')}  stream +{into // 3600}:{into // 60 % 60:02d}  {line}\n")
    return len(lines)


def ollama_up():
    subprocess.run(["docker", "start", "df-ollama"], check=False, capture_output=True)
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=5)
            return
        except OSError:
            time.sleep(2)


def out_of_calls():
    path = overseer.HOME / "calls.json"
    return path.exists() and json.loads(path.read_text()).get(time.strftime("%Y-%m-%d"), 0) >= overseer.DAILY_CALLS


def publish_memorial():
    """Add a fallen fort's graveyard to the project on GitHub. Only that folder is committed."""
    try:
        if not overlay.save_memorial():
            return
        folder = str(overlay.MEMORIALS)
        for command in (["add", folder], ["commit", "-m", "A fort has fallen", "--", folder], ["push"]):
            subprocess.run(["git", "-C", str(fort.ROOT), *command], check=True, capture_output=True, timeout=120)
    except (OSError, subprocess.SubprocessError, ValueError) as error:  # never stop the show for this
        print(f"(memorial not published: {type(error).__name__})", flush=True)


def stop(signum, frame):
    raise KeyboardInterrupt


def main():
    args = sys.argv[1:]
    if args != ["--live"] and len(args) != 2:
        raise SystemExit(__doc__)
    live = args == ["--live"]
    env = {**os.environ, "DF_NAME": os.environ.get("DF_NAME", "df-lab")}
    signal.signal(signal.SIGTERM, stop)
    overseer.HOME.mkdir(parents=True, exist_ok=True)

    def start_stream():
        return subprocess.Popen([str(fort.ROOT / "overlay.py"), *args], env=env, start_new_session=True)

    game, stream = None, start_stream()
    # replies to !why and friends; it stops by itself if no bot token is set up
    chat = subprocess.Popen([str(fort.ROOT / "chat.py")], env=env, start_new_session=True) if live else None
    # feeds the viewers' Twitch panel, if a relay token is set up
    panel = None
    if live and (pathlib.Path.home() / ".df-relay-token").exists():
        panel = subprocess.Popen([str(fort.ROOT / "relay" / "push.py")],
                                 env={**env, "RELAY_URL": "https://df-agent-production.up.railway.app"},
                                 start_new_session=True)
    # viewers' Channel Points rewards; points are refunded whenever there is no game to act on
    balls = None
    if live and (pathlib.Path.home() / ".df-twitch.json").exists():
        balls = subprocess.Popen([str(fort.ROOT / "curveballs.py"), "listen"], env=env, start_new_session=True)
    started, next_try, failures = 0.0, 0.0, 0
    if LOG.exists() and LOG.stat().st_size > 5_000_000:
        LOG.replace(LOG.with_suffix(".old.txt"))
    log = LOG.open("a")
    streaming_since, heard = time.monotonic(), len(voice.lines(overlay.log_rows()))
    try:
        while True:
            if stream.poll() is not None:
                if not live:
                    break  # the rehearsal recording is finished
                print("stream stopped; starting it again", flush=True)
                time.sleep(15)
                stream, streaming_since = start_stream(), time.monotonic()
            if balls and balls.poll() is not None:  # the listener only waits and asks Twitch; start it again
                balls = subprocess.Popen([str(fort.ROOT / "curveballs.py"), "listen"], env=env, start_new_session=True)
            heard = note_highlights(heard, streaming_since)
            if game and game.poll() is None and time.monotonic() - started > STUCK_AFTER and quiet_for() > STUCK_AFTER:
                print("the overseer has gone quiet; restarting it", flush=True)
                os.killpg(game.pid, signal.SIGKILL)
                game.wait()
            if game and game.poll() is not None:
                # a run that dies young is probably broken, so wait longer each time
                failures = failures + 1 if game.returncode and time.monotonic() - started < 300 else 0
                next_try = time.monotonic() + min(20 * 2 ** failures, 600)
                print(f"fort run ended (code {game.returncode})", flush=True)
                game = None
                if live and not os.environ.get("NO_MEMORIALS"):  # rehearsals do not go into the record
                    publish_memorial()
            if not game and time.monotonic() >= next_try and not out_of_calls():
                ollama_up()
                # a killed run can leave its container behind, which would block the next one
                subprocess.run([str(fort.ROOT / "df.sh"), "stop"], env=env, check=False, capture_output=True)
                game = subprocess.Popen([str(fort.ROOT / "overseer.py"), "--model", MODEL, "--stream"], env=env,
                                        stdout=log, stderr=log, start_new_session=True)
                started = time.monotonic()
            time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        for process in (balls, panel, chat, stream, game):
            if process and process.poll() is None:
                process.send_signal(signal.SIGINT)  # lets each one shut its containers down
                try:
                    process.wait(60)
                except subprocess.TimeoutExpired:
                    process.kill()
        subprocess.run([str(fort.ROOT / "df.sh"), "stop"], env=env, check=False, capture_output=True)


if __name__ == "__main__":
    main()
