# df-agent

An open-source agent that plays Dwarf Fortress. Early days.

    game (DF + DFHack) -> summary -> decider -> action -> game

Plain code does the routine work. A model is called only for events, with a hard
daily limit. The decider is swappable (rules, Claude, a local model, chat vote).

## Run the game headless

    ./df.sh build
    ./df.sh start
    ./df.sh log
    ./df.sh run help
    ./fort.py summary
    ./fort.py watch
    ./fort.py do gates
    ./df.sh stop

Dwarf Fortress is downloaded at build time from Bay 12 Games and is not part of
this repository or covered by its license.

See [docs/plan.md](docs/plan.md). Code is MIT licensed; `docker/autoload.lua` is
ISC (see `third_party/`).
