#!/usr/bin/env python3
"""Answer !news, !why, !rules, !stock, !deaths and !git in Twitch chat, and announce big news, deaths, rule changes, records and fallen forts.

Needs these lines in ~/.config/twitch-stream/env (the token is a secret; never commit or paste it):
    TWITCH_BOT_TOKEN=...          a user token with the chat:read and chat:edit scopes
    TWITCH_BOT_NAME=...           the account that token belongs to
    TWITCH_CHANNEL=gameoctane     the channel to sit in

Only those commands are looked at. Nothing else in chat is stored, and none of it reaches the model.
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


def listen(token, name, channel, seen):
    with socket.create_connection(("irc.chat.twitch.tv", 6697), timeout=30) as raw:
        with ssl.create_default_context().wrap_socket(raw, server_hostname="irc.chat.twitch.tv") as server:
            server.settimeout(10)  # wake now and then to announce news
            send = lambda text: server.sendall((text + "\r\n").encode())
            send(f"PASS oauth:{token.removeprefix('oauth:')}")
            send(f"NICK {name.lower()}")
            send(f"JOIN #{channel}")
            last, buffer = {}, b""
            heard = time.monotonic()
            while True:
                try:
                    for text in commands.latest_news(seen):
                        send(f"PRIVMSG #{channel} :{' '.join(text.split())}")
                        print(f"{time.strftime('%T')} chat: announced {text[:60]}", flush=True)
                        time.sleep(2)
                except (ValueError, KeyError) as error:  # records mid-write
                    print(f"(chat news failed: {type(error).__name__})", flush=True)
                try:
                    data = server.recv(4096)
                except TimeoutError:
                    if time.monotonic() - heard > 600:  # Twitch pings about every five minutes
                        return
                    continue
                if not data:
                    return
                heard = time.monotonic()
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
    seen = {}  # what has been announced, kept across reconnects
    while True:
        try:
            listen(env[needed[0]], env[needed[1]], env[needed[2]].lower().lstrip("#"), seen)
        except OSError as error:
            print(f"(chat disconnected: {type(error).__name__})", flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
