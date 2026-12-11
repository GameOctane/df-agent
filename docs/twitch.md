# Twitch page and going live

## Page text (drafts)

**Title:** An AI learns Dwarf Fortress by getting everyone killed | !why !rules !news !stock !git

**Category:** Dwarf Fortress

**Panel: What is this?**
A small AI model, running on a home server, is in charge of this fortress. Nobody taught it how to play.
It writes its own rulebook, follows it, and rewrites it when things go wrong. Things go wrong.
Every fort starts with what it wrote down after the last one.

**Panel: Chat commands**
!why: why it did the last thing
!news: the latest events, and the newest chronicle
!rules: its current rulebook
!stock: what the fort has in store
!deaths: who has died in this fort
!git: the code and the memorials
Chat cannot give it orders, and it never reads chat.

**Panel: Credits**
Music by Alexander Nakarada (https://creatorchords.com), licensed under CC BY 4.0
(https://creativecommons.org/licenses/by/4.0/).
Parchment texture by Caleb Kimbrough, CC BY 2.0.
Voice: Kokoro (Apache 2.0). Game: Dwarf Fortress by Bay 12 Games; DFHack.

The voice and the overseer's decisions are computer-generated.

## Chat bot

Add the three lines described at the top of `chat.py` to `~/.config/twitch-stream/env`.

## Start on boot

Only when you want to be live all the time:

    mkdir -p ~/.config/systemd/user
    cp ~/df-agent/deploy/df-show.service ~/.config/systemd/user/
    sudo loginctl enable-linger $USER
    systemctl --user daemon-reload
    systemctl --user enable --now df-show

Stop broadcasting: `systemctl --user disable --now df-show`
