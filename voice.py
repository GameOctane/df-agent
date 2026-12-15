"""The overseer's voice on the stream: Kokoro "Onyx", run in the df-tts container (build: docker build -t df-tts tts).

Speaker reads new decisions, rulebook changes and deaths from the log, and writes them into a pipe as
raw sound (silence in between) for ffmpeg to mix under the music.
"""
import os
import subprocess
import threading
import time
import wave

import fort
from overseer import english

VOICE = "kokoro:am_onyx"
RATE = 24000  # what Kokoro produces
DELAY = 0.5   # seconds the picture runs behind the sound, measured; the voice waits for it
FOLDER = fort.ROOT / "runs" / "voices"


def lines(rows):
    """What is worth saying, in log order: [text]."""
    said = []
    for row in rows:
        if row.get("who") == "thought" and row.get("why") and not row["why"].startswith("("):
            said.append(english(row["why"]))
        elif row.get("musing"):  # a step on the way to a decision
            said.append(f"Looking at {row['menu']}. {english(row['musing'])}")
        elif row.get("final"):
            said.append("The fort has fallen. " + row["final"])
        elif "rethought" in row and row.get("thought"):
            said.append("I am changing my rules. " + row["thought"])
        elif row.get("puzzled"):  # its answer to what does not make sense (watch.py); only ever shown
            said.append("Something puzzles me. " + row["puzzled"])
        for who in row.get("undone", []):
            said.append(f"{who.split(' \"')[0]} did not die after all: the game was reloaded to before it.")
        for part in row.get("changed", "").split(";"):
            if " DIED (" in part:
                name, cause = part.strip().split(",")[0].split(' "')[0], part.rsplit("(", 1)[1].rstrip(") ")
                said.append(f"{name} has died. Cause: {cause.lower()}.")
    return said


def synthesize(text):
    """Raw 16-bit mono sound for a line."""
    FOLDER.mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--cpus", "4", "--user",
                    f"{os.getuid()}:{os.getgid()}", "-v", f"{FOLDER}:/out", "df-tts", VOICE, "/out/line.wav", text],
                   check=True, capture_output=True, timeout=180)
    with wave.open(str(FOLDER / "line.wav")) as f:
        return f.readframes(f.getnframes())


class Speaker:
    """Feeds a named pipe in real time. Call hear(rows) as the log grows."""

    def __init__(self, read_rows):
        FOLDER.mkdir(parents=True, exist_ok=True)
        self.pipe = FOLDER / "voice.pipe"
        self.pipe.unlink(missing_ok=True)
        os.mkfifo(self.pipe)
        self.read_rows, self.pending, self.stop = read_rows, b"", threading.Event()
        self.caption = ""  # the words being spoken right now, for subtitles
        # say only the latest line from before we started
        self.heard = max(len(lines(read_rows())) - 1, 0)
        for work in (self._feed, self._prepare):
            threading.Thread(target=work, daemon=True).start()

    def _prepare(self):
        while not self.stop.wait(3):
            said = lines(self.read_rows())
            if len(said) <= self.heard or self.pending:
                self.heard = min(self.heard, len(said))  # a new fort starts a new log
                continue
            self.heard = max(self.heard, len(said) - 3)  # if it falls behind, drop the oldest
            text = said[self.heard]
            self.heard += 1
            if text in said[max(self.heard - 6, 0):self.heard - 1]:
                continue  # do not repeat itself
            try:
                sound = synthesize(text)
                wait = bytes(int(DELAY * RATE) * 2)
                self.caption, self.pending = text, wait + sound
            except (subprocess.SubprocessError, OSError, wave.Error) as error:
                print(f"(voice failed: {type(error).__name__})", flush=True)

    def _feed(self):
        chunk = RATE // 10 * 2  # a tenth of a second
        try:
            with open(self.pipe, "wb", buffering=0) as out:  # waits for ffmpeg to open it
                due = time.monotonic()
                while not self.stop.is_set():
                    sound, self.pending = self.pending[:chunk], self.pending[chunk:]
                    # the words leave the screen late by DELAY too, so clear them that much early
                    if len(self.pending) <= int(DELAY * RATE) * 2:
                        self.caption = ""
                    out.write(sound.ljust(chunk, b"\0"))
                    due += 0.1
                    time.sleep(max(due - time.monotonic(), 0))
        except BrokenPipeError:
            pass

    def close(self):
        self.stop.set()
        self.pipe.unlink(missing_ok=True)
