# df-agent

An open-source agent that plays Dwarf Fortress, headless, on a Linux box. Early days.

<img src="docs/images/fort.png" alt="A fort level in Dwarf Fortress Classic: bedrooms, a dining hall and workshops" width="350">

<sub>The built-in test fort (Dreamfort), used for development. The agent did not build it.</sub>

Plain code does the routine work. Later a model will be called only for events, with a hard
daily limit, and eventually Twitch chat will get a say.

```
game (DF + DFHack) -> summary -> decider -> action -> game
```

## Status

| Piece | State |
|---|---|
| Headless game in Docker | Works |
| Fort summary and event log | Works |
| Actions: pause, brew, barrels, cook, gates, blueprints | Works, with the caveats in [docs/plan.md](docs/plan.md) |
| Survival test harness | Works, still being shaken out |
| Starter rules | Early: wood, still, carpenter, gathering, brewing. No farm or bedrooms yet |
| Model decider, chat, stream | Not started |

## Quick start

You need Linux (x86-64), Docker and Python 3. The game is downloaded when the image is built.

```bash
./df.sh build
./df.sh start        # loads the built-in test fort; give it a minute
./fort.py summary
```

```
Year 7, winter
Population   78   Idle        28
Drink      3075   Meals     1583   Raw food  1212
Threats       0   Deaths       0
```

```bash
./fort.py watch      # log events to runs/
./fort.py do gates   # see ./fort.py for all actions
./df.sh stop
```

## Measuring a decider

```bash
./run.py none  --fort NAME   # baseline: do nothing
./run.py basic --fort NAME   # starter rules
```

Runs need a fresh-embark save in `saves/NAME/` (the folder containing `world.sav`). No save is
included yet, so you have to make one yourself.

## Layout

| Path | What it is |
|---|---|
| `df.sh` | Build, start and stop the game |
| `fort.py` | Summary, event log, actions |
| `rules.py` | Deciders: summary in, actions out |
| `run.py` | Survival test harness |
| `scripts/` | Lua that runs inside the game; `act.lua` is the full list of what an agent may change |
| `blueprints/` | Quickfort blueprints |
| `docker/` | Headless game image |
| `docs/` | [Plan](docs/plan.md) and [prior art](docs/prior-art.md) |

## Safety

The game container has no network. It runs with `seccomp=unconfined`, which DFHack needs and which
loosens Docker's sandbox, so run it only on a machine where you accept that.

## Credits and license

Code is [MIT](LICENSE). `docker/autoload.lua` comes from
[alexanderolvera/dfhack-mcp](https://github.com/alexanderolvera/dfhack-mcp) (ISC, see `third_party/`).
Built on [DFHack](https://github.com/DFHack/dfhack).

Dwarf Fortress is by [Bay 12 Games](https://www.bay12games.com/dwarves/). It is not part of this
repository or covered by its license, and this project is not affiliated with them.
