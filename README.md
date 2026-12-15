# df-agent: a clueless overseer

A small AI model runs a Dwarf Fortress fort. Nobody tells it how to play. It writes its own rulebook,
follows it, rewrites it when things go wrong, and carries it into the next fort after everyone dies.
The goal it is given: survive as long as possible. It is slow, it is often wrong, and that is the point.

Built for a Twitch stream ([GameOctane](https://www.twitch.tv/gameoctane)), for fun.

## Follow along

- [Memorials](docs/memorials/README.md): a graveyard for every fort it loses
- [Lessons learned](docs/lessons.md): what went wrong while building this, and what fixed it
- [Early test results](docs/overseer-results.md): what the early tests showed, mistakes included
- [Notes and plans](docs/plan.md): what we are trying, and ideas for later

Progress so far, once forts have fallen: [days survived](docs/memorials/progress.png) and [its rulebook](docs/memorials/rulebook.json).

## How it learns

```
look at the fort -> run its own rules and next procedure step -> if the book has nothing, ask the model
        ^                                                                       |
        +------------------------- two game weeks pass <------------------------+
```

It rethinks its rulebook when something goes wrong (a death, nothing left to drink) and when a fort
ends. Every game year it also looks back on the year, and a chronicle chapter is written. The rulebook has two parts: a **procedure** for a new fort and **standing rules** such as "when
drink is below 10, gather". Once written, these run without asking the model, with two exceptions: when drink
or food is at 0 it is asked as well, and a rule or step that has run 3 times without its number getting better is
held, so the turn goes to the model.

Every prompt starts with an index of the build menus (every building name, as the game lists it), so it can see
what exists without opening each menu. Nothing says which entry to pick.

The model is not trained or fine-tuned. What it learns lives in the rulebook and a notebook of troubles.

### What it is given, and what it is not

- It sees facts a player could see: stocks, complaints, announcements, cancelled jobs, what each dwarf is
  doing. No advice on how to play.
- It chooses from a list of actions, written by us, under the headings and names of the game's own menus.
  What cannot be done yet says what is missing ("needs logs"). A player can still do more than it can: it
  picks from ready-made rooms and places rather than drawing them, and there are no work orders or
  petitions. It can only write rules using actions from the list.
- It gets one order each time the game is paused, then two game weeks pass.
- Our code handles some chores itself, such as picking a crop where it has not chosen one and closing
  message boxes.

So "nobody taught it" means no strategy, not no help at all.

**One shortcut, stated openly: trading.** The depot, the hauling and the caravan are the game's own, but the game's trade screen can't be driven from code, so **our code does the haggling**: goods carried to the depot are swapped for merchant goods worth two thirds as much. A broker has to be appointed, but doesn't have to walk over, and merchants are never offended.

## On stream

720p overlay with a symbol key and its current rulebook, a camera that goes looking for trouble, a
synthetic voice reading its thoughts with subtitles, the news, the choices it is weighing while it thinks,
and a memorial when a fort falls. A decision takes about five minutes on the server it runs on, and the
game stays paused meanwhile.

Chat commands: `!why`, `!rules`, `!news`, `!stock`, `!deaths`, `!git`. Chat cannot give orders, and the model never
reads chat. Viewers can spend Channel Points to send the fort a gift or a trouble, or to name a dwarf
([curveballs](docs/curveballs.md)); names are filtered.

## Running it

You need Linux (x86-64), Docker, Python 3 with Pillow, and ffmpeg. No GPU: a decision takes
minutes. Only one machine has ever run this, so expect rough edges.

```bash
./df.sh build                          # downloads the game into a headless image
docker run -d --name df-ollama -p 127.0.0.1:11434:11434 -v df-ollama:/root/.ollama \
  -e LLAMA_ARG_CACHE_RAM=1024 ollama/ollama
docker exec df-ollama ollama pull gemma4:12b
DF_NAME=df-lab ./overseer.py --model gemma4:12b
```

By default `./df.sh build` downloads the free "Classic" Linux game (53.17) and DFHack (53.17-r1).
To use an installed copy instead, such as the Steam version, install DFHack for it and pass its
folder:

```bash
./df.sh build "$HOME/.steam/steam/steamapps/common/Dwarf Fortress"
```

The folder must contain `dwarfort`, `dfhack`, `hack/libdfhack.so`, and `data/init/init_default.txt`.
DFHack must match the game version; its Steam app installs into the same folder. The scripts are
written for 53.17, so use that version for the local game too. The image uses that game and DFHack,
keeps the game's display setting (the Steam graphics tileset by default) with sound off, and still
downloads the Dreamfort test save. Only the Linux build is supported. The local build uses Docker's
build-context feature, so it needs BuildKit (Docker 23 or newer); the default download command is
unchanged. The rest of the instructions are the same.

To record the whole show to a file, also run `docker build -t df-tts tts` and put some mp3s in `music/`:

```bash
./show.py 900 runs/video/test.mp4
```

`./show.py --live` broadcasts to **your own** Twitch channel. Put your keys in `~/.config/twitch-stream/env`,
outside the project, and never commit them:

```
TWITCH_KEY=your_stream_key
```

Chat commands need three more lines, described at the top of `chat.py`. Change the link that `!git`
replies with in `commands.py` if you publish your own version. More in [docs/twitch.md](docs/twitch.md).

## Layout

| Path | What it is |
|---|---|
| `overseer.py` | The loop: look, act, ask, remember |
| `rulebook.py` | The rulebook it writes |
| `scripts/` | Lua inside the game: what it can see and do |
| `show.py`, `overlay.py`, `voice.py`, `chat.py` | The stream |
| `df.sh`, `docker/` | The headless game |
| `fort.py`, `rules.py`, `run.py` | An earlier fort run by fixed rules, and its survival test |
| `chronicle/` | A chapter for each game year, and for each fallen fort |
| `curveballs.py`, `clean.py` | Channel Points gifts and troubles, and the name and word filter |
| `extension/`, `relay/` | A Twitch extension and the relay that feeds it |
| `.github/workflows/stream-alert.yml` | Opens an issue when the stream goes off air |

## Safety

The game container has no network. It runs with `seccomp=unconfined`, which DFHack needs and which
loosens Docker's sandbox, so run it only on a machine where you accept that.

## Credits and license

Much of the code was written with [Claude Code](https://claude.com/claude-code). The model that plays
the game is Gemma, running locally.

Code is [MIT](LICENSE). `docker/autoload.lua` comes from
[alexanderolvera/dfhack-mcp](https://github.com/alexanderolvera/dfhack-mcp) (ISC, see `third_party/`).
Built on [DFHack](https://github.com/DFHack/dfhack). Artwork credits are in
[chronicle/art/CREDITS.md](chronicle/art/CREDITS.md). Stream music is by Alexander Nakarada
(CC BY 4.0), not included here. The idea of giving the chronicler each dwarf's personality came from
[df-storyteller](https://github.com/Been012/df-storyteller) by Been012 (MIT).

Dwarf Fortress is by [Bay 12 Games](https://www.bay12games.com/dwarves/). It is not part of this
repository's license, and this project is not affiliated with them. `saves/egenber/` is game data
generated by Dwarf Fortress, included for repeatable tests; the MIT license does not cover it.

### Wiki lookups (trial)
At each menu question she may write a few words to look up in the [Dwarf Fortress Wiki](https://dwarffortresswiki.org)
(text under the GFDL and MIT licences). She is asked again with the start of the best page in front of her. Nothing
is pushed at her. Every lookup is written to `runs/overseer/lookups.jsonl`; judge the trial by whether she uses it and
acts differently afterward.
