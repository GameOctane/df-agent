#!/usr/bin/env python3
"""Answer !why, !rules and !deaths in Twitch chat.

Needs these lines in ~/.config/twitch-stream/env (the token is a secret; never commit or paste it):
    TWITCH_BOT_TOKEN=...          a user token with the chat:read and chat:edit scopes
    TWITCH_BOT_NAME=...           the account that token belongs to
    TWITCH_CHANNEL=gameoctane     the channel to sit in

Only those three words are looked at. Nothing else in chat is stored, and none of it reaches the model.
"""
import pathlib
import re
import socket
import ssl
import time

import commands

COOLDOWN = 20  # seconds before the same command is answered again


def settings():
    path = pathlib.Path.home() / ".config" / "twitch-stream" / "env"
    text = path.read_text() if path.exists() else ""
    return dict(re.findall(r"""^(?:export )?(TWITCH_[A-Z_]+)=["']?([^"'\s]+)""", text, re.M))


def handle(line, channel, last, now):
    """What to send back for one line from the server, or None."""
    if line.startswith("PING"):
        return "PONG" + line[4:]
    found = re.match(r"(?:@\S+ )?:\S+ PRIVMSG #\S+ :(.*)", line)
    if not found or not found[1].split():
        return None
    word = found[1].split()[0].lower()
    if word not in commands.COMMANDS or now - last.get(word, -COOLDOWN) < COOLDOWN:
        return None
    last[word] = now
    return f"PRIVMSG #{channel} :{' '.join(commands.answer(word).split())}"


def listen(token, name, channel):
    with socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=30) as raw:
        with ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv") as server:
            server.settimeout(600)  # Twitch pings about every five minutes
            send = lambda text: server.sendall((text + "\r\n").encode())
            send(f"PASS oauth:{token.removeprefix('oauth:')}")
            send(f"NICK {name.lower()}")
            send(f"JOIN #{channel}")
            last, buffer = {}, b""
            while data := server.recv(4096):
                *lines, buffer = (buffer + data).split(b"\r\n")
                for line in (x.decode(errors="replace") for x in lines):
                    if "authentication failed" in line:
                        raise SystemExit("Twitch refused the bot token")
                    try:
                        reply = handle(line, channel, last, time.monotonic())
                    except (OSError, ValueError, KeyError) as error:  # records mid-write
                        print(f"(chat reply failed: {type(error).__name__})", flush=True)
                        continue
                    if f" JOIN #{channel}" in line:
                        print(f"chat: joined #{channel}", flush=True)
                    if " NOTICE " in line:  # why Twitch refused a message
                        print(f"chat: {line.split(' NOTICE ', 1)[1]}", flush=True)
                    if reply:
                        send(reply)
                        if reply.startswith("PRIVMSG"):
                            word = line.rsplit(" :", 1)[-1].split()[0]
                            print(f"{time.strftime('%T')} chat: answered {word}", flush=True)


def main():
    env = settings()
    needed = ("TWITCH_BOT_TOKEN", "TWITCH_BOT_NAME", "TWITCH_CHANNEL")
    if not all(env.get(key) for key in needed):
        print("chat commands off: no bot token set up", flush=True)
        return
    while True:
        try:
            listen(env[needed[0]], env[needed[1]], env[needed[2]].lower().lstrip("#"))
        except OSError as error:
            print(f"(chat disconnected: {type(error).__name__})", flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
