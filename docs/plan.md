# Plan

## Order of work
1. [x] Survey existing projects ([prior-art.md](prior-art.md))
2. [x] Dwarf Fortress + DFHack headless (`./df.sh`)
3. [ ] Fort summary (population, food, drink, idle, threats, deaths) **and an append-only event log from the first fort**
4. [ ] Actions: pause/unpause, apply blueprint, queue brew/cook, drawbridge
5. [ ] Rule loop, measured by survival time
6. [ ] Add a model

## Design rules
- Each decision is a list of valid options; any decider picks one.
- Model calls start fresh: short summary plus a few journal lines. Hard daily limit.
- Do not train on Claude outputs without checking Anthropic's terms.

## Later: stream and audience
- Chat: `!join` names a dwarf, `!mydwarf`, votes on offered options. If nobody votes, the decider chooses.
- Chat never writes commands, raw chat never reaches the model, names are filtered, cooldowns apply.
- Story: code records facts; the model writes a chapter per season and an ending per fort.
- Display: overlay first, then a web page, then a Twitch Extension (Fort, Dwarves, Chronicle, Graveyard).
- Measure CPU headroom before adding a second stream to the server.

## Known quirks (DF 53.17, DFHack 53.17-r1)
- The first unpause after loading re-pauses after one tick (cause unknown). Unpausing again works.
- Speed with 78 dwarves: about 80 ticks per second, so a game year (403,200 ticks) is about 85 minutes.
- The Dreamfort test save is an established fort (year 7, 78 citizens): fine for development,
  too comfortable for measuring survival. A fresh embark save is needed before step 5.
