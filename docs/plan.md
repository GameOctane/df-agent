# Plan

## Order of work
1. [x] Survey existing projects ([prior-art.md](prior-art.md))
2. [x] Dwarf Fortress + DFHack headless (`./df.sh`)
3. [x] Fort summary and event log (`./fort.py`)
4. [x] Actions: pause/unpause, brew, cook, gates, blueprint (`./fort.py do`)
5. [x] Rule loop, measured by survival (`./run.py none|basic`)
6. [ ] Add a model

## Design rules
- Each decision is a list of valid options; any decider picks one.
- Target decider and writer: a local open model on this server (no GPU). Claude is only an optional swap-in.
- Model calls start fresh: short summary plus a few journal lines. Hard daily limit.
- Do not train on Claude outputs without checking Anthropic's terms.

## Later: stream and audience
- Chat: `!join` names a dwarf, `!mydwarf`, votes on offered options. If nobody votes, the decider chooses.
- Chat never writes commands, raw chat never reaches the model, names are filtered, cooldowns apply.
- Story: code records facts; the model writes a chapter per season and an ending per fort.
- Display: overlay first, then a web page, then a Twitch Extension (Fort, Dwarves, Chronicle, Graveyard).
- Live ticker on the overlay: code-written, instant. Only notable events (deaths, arrivals, caravans, moods,
  sieges, births, milestones), repeats merged. No model needed.
- Measure CPU headroom before adding a second stream to the server.

## Known quirks (DF 53.17, DFHack 53.17-r1)
- The first unpause after loading re-pauses after one tick (cause unknown). Unpausing again works.
- Speed with 78 dwarves: about 80 ticks per second, so a game year (403,200 ticks) is about 85 minutes.
- Two forts: the built-in Dreamfort (`./df.sh start`, established, for development) and a fresh
  embark, Egenber (`./df.sh start egenber`, in `saves/egenber/`), for survival runs.
- Actions are requests: dwarves need game time to do them. New orders wait for the manager's approval.
- `lever list` shows bridges as "raised" even when lowered; read `gate_flags.raised` instead.
- Death cause read as NONE in a forced-death test; cause reporting is unverified.

## Later: channel points, Bits and new forts
- Channel point and Bit rewards trigger items from a fixed menu (name a dwarf, move the camera, a chronicle
  entry, a gift or a trouble), with cooldowns. Needs Affiliate or Partner. Check Twitch's current rules first.
- When a fort falls on stream: write its ending, add it to the graveyard, embark again in the same world
  automatically. New world only if no site is left. Test runs instead reload the same save.

## Step 5 status
- Works: uncapped speed (about 300 ticks/s with 7 dwarves), manager appointment, workshop placement, shrub gathering.
- A script-appointed manager must also be added to `assignments_by_type.MANAGE_PRODUCTION`, or orders
  never start. With that fix an order went active; completion not yet seen. Brewing and barrels are still added
  straight to the workshop (`add_jobs` in `scripts/act.lua`). `cook` still uses a manager order.
- Workshops stay unbuilt without wood, so enable autochop before expecting them.
- Announcement popups (e.g. the autumn caravan) freeze the game; `run.py` logs and closes them.

## Later: caravans and other popups
- A popup is an event for the decider, not just something to close. Today `run.py` only logs and closes it.
- Caravan: depot, trade goods and hauling are rule work; what to buy is a decision (model or chat vote),
  with a deadline. Check what DFHack offers for the trade screen first.

## References
- Twitch Extensions: https://dev.twitch.tv/docs/extensions

## Results (one game year from `saves/egenber`, one run each, 2026-12-07)

| Decider | Dwarves at end | Deaths | Days without drink |
|---|---|---|---|
| none | 9 | 11 | 196 of 336 |
| basic | 18 | 0 | 0 |
- Rerun of `none` with causes recorded: 19 deaths, 3 alive; recorded causes were all HUNGER.

## Local model trial (2026-12-07)
- `qwen3:8b` in Ollama (container `df-ollama`, 6 cores, bound to 127.0.0.1): about 3 tokens/s, about 40 s
  per highlights page once loaded, about 6 GB memory. `./chronicle/write.py chronicle/egenber-facts.txt`
- In 3 takes it got facts wrong or invented them (wrong death counts, "from the north", a made-up cause
  and effect). Not safe to publish unchecked. Next: one event per call, check names and numbers in code,
  and compare another model.
- Farm: `autofarm` picked inedible dimple cups, so the `farm` action sets plump helmets itself. Hillside openings are ramps, not floors.
- `qwen3:4b` (same 8 events, same load): printed its reasoning instead of an answer, even with `think: false`
  and `/no_think`; all 8 rejected, about 150 s. `qwen3:8b`: about 125 s, 7 of 8 usable. Next: try a
  small non-reasoning model. Server CPU is 8 physical cores (Xeon E5-2643).

## The notebook (learning between forts): first version in notebook.py, `./run.py learner`
- After a fort, turn recorded causes into lessons that change settings (farm size, brew threshold, gate timing).
  No model training. Lessons are readable and can be shown on stream.
- Only act on clear causes or patterns across several forts. It can tune actions that exist, not invent new ones.
- Start with starvation -> bigger, earlier farm.
- Extension/web page tabs: Now (stats, ticker), Lessons (incl. crossed-out), Chronicle, The Fallen, Forts
  (survival per attempt, the evidence it improves). Build as a plain web page first.
- Look: keep the classic text graphics (decided 2026-12-07). Make it readable with camera, zoom and labels, not a tileset.
- `basic` with farm, 2 years, one run: 7 -> 18 dwarves, 0 deaths, 0 days without drink, lowest drink 27, lowest food 60.

## Next (chosen 2026-12-07): new dangers, then viewer curve balls
1. Defences: wall, drawbridge, lever, and a rule for when to raise it.
2. One danger that can be triggered on purpose (check DFHack can; create-unit crashed).
3. Lesson from it. 4. Channel points trigger the same dangers (needs Affiliate/Partner and app authorisation).
- Also pending: reload last save after a crash (twice, then new fort); enable deploy/*.service when approved.
- Learner experiment, 1 year each, same start: fort 1 (blank) 2 deaths, food 0; fort 2 (learned food) 0 deaths,
  food 125; fort 3 0 deaths, food 114. No drink in any for over half the year, and no thirst deaths.
  One blank fort only (earlier `none` runs had 11 and 19 deaths), so repeat before claiming it.
- 2026-12-07: Channel Points tested end to end (a duckling took the redeemer's name). All rewards off and
  listener stopped until the fort is on stream. Wanted: camera jumps to redemptions / "show me my duck",
  curve balls on ticker and panel, protect or not protect named animals, more negative curve balls.
- Wanted (user): the agent should build many more kinds of buildings. Try DFHack's Dreamfort blueprint
  library in stages before hand-writing blueprints; it needs suitable ground, which Egenber may not have.
- Dreamfort site on Egenber: 45x45 around 24,165,164 is 98% flat, 98% soil below, no water (sampled).
  Next: quickfort orders for the core stages, then /surface1 there in a lab game, stage by stage.
- 2026-12-07 lab: surface1, surface2, farming1, central stairs, industry1 (rock, z161), farming2 all completed on Egenber: 53 buildings, 19 dwarves, 0 deaths, drink 117, raw food 290, within year 1. industry1 was added by hand mid-run; dreamfort.py now has the order but has not been run clean.

## Learning from mistakes (user, 2026-12-07)
Wanted: learn from no food or drink, upset dwarves, no defences, etc. Done: deaths and near misses for
food/drink. Recorded without remedy: unhappy dwarves, violent deaths. Next: describe each Dreamfort stage
(cost, requirement, purpose), a swappable chooser (script, rules, notebook, local model, poll), remedies =
dining hall/bedrooms for unhappiness, walls/gates for raids; compare forts per chooser.

## The vision (user, 2026-12-07) — supersedes the scripted-fort direction
Our own agent that starts clueless and learns Dwarf Fortress by failing, in public. Goal given to it:
survive as long as possible. No pre-built designs: it gets the map, the complaints, the basic verbs and the
rules/wiki, then chooses. Failure and comedy are wanted. Later reuse for another game (OpenTTD).
Proposed first step ("clueless overseer"): pause; read complaints, stocks and a small text map; a local model
picks one of about six primitive actions (dig a room WxH at a place, place furniture, build a workshop, make an
item, farm, gather); run a few days; record what changed; keep lessons in the notebook that the next choice
reads. Main risk: so inept that nothing happens. Test for that first.

## Community (user, 2026-12-07)
Open source so others run their own overseer; a place to share stories and lessons and compare approaches.
Order: (1) a standard "fort story" export file, (2) our own page (Railway or GitHub Pages), (3) submissions
by GitHub pull request, reviewed by a human, (4) uploads on the site only once moderation, limits and a
removal route exist. Show claims as self-reported unless the run can be reproduced.
- Setup option: "share your fort stories?" default No; show exactly what is sent; strip viewer names; nickname only; deletion route; rate limits; review before public; update privacy page first.
- A shared story has two layers: a scorecard (days, deaths, lessons in order) and the full saga (who did what,
  what was tried and why, good and bad calls). Announcements are now logged by run.py (from 2026-12-07);
  combat blow-by-blow needs condensing. Viewer names are stripped before sharing.
- Dreamfort clean run (stopped 2026-12-07, direction changed): 55 buildings, 8 never built, farming2 and industry2 stalled; services not reached. Kept only as reference.

## Clueless overseer: first version (`DF_NAME=df-lab ./overseer.py`)
- Each turn: pause, list the possible actions (dig, workshop, make, put furniture, farm, gather, fell, wait),
  the model picks one with a reason, run 14 days, journal what changed. `--random` runs without a model.
- Lessons (`runs/overseer/notebook.json`): the game's cancellation reasons and death causes, counted, plus
  one conclusion written by the model when a fort ends (may be wrong; nothing crosses it out yet).
- Random choices, 21 turns: rooms dug, workshops finished, drink brewed, farm plot laid. So things do happen.
- `qwen3:8b`: about 2 minutes a decision on CPU. `qwen3:4b` works when the answer is held to a JSON schema,
  about twice as fast. Ollama is capped at 4 cores, so use 4 threads.
- Not yet: supervisor, panel and chronicle still run the old `learner`.

## Fairness rule (user, 2026-12-07)
The overseer sees what a player would see, no more and no less. To fix once the current run ends:
- Farm plots: report what can be planted there (as the plot menu does); plant surface crops outdoors when
  seeds exist. Today outdoor plots never get a crop.
- Dig sites: `find_site` looks into unrevealed ground and names it soil or rock; a player could not.

## Going live (user, 2026-12-08)
The overseer goes live with an empty notebook. Lessons from test forts never carry over to the stream.

## Fresh start (user, 2026-12-08)
The rule-based fort was retired: df-supervisor and df-relay-push are stopped and disabled. Overlay and Twitch
extension need changing for the overseer. Old records are in runs/archive-20261208/ (not in git).

## Stream ideas (user, 2026-12-08)
- Voice: read the overseer's reasons aloud (local TTS such as Piper; ask before installing).
- Chat commands `!why`, `!rules`, `!deaths`, answered by code from records. Gemma never reads chat.
- `!deaths` with a story line, e.g. "Grogur picked a fight with a rabid squirrel" (needs the killer recorded).
- Saved and resumed forts, then different maps, then the overlay.

## Save and resume (2026-12-08)
The overseer saves the game and its state after every turn (runs/overseer/checkpoint/) and carries on from
there; `--new` abandons the saved fort. Tested once with random choices. Not yet started automatically after a reboot.

## Map age limit (user idea, 2026-12-08, number not decided)
Retire a fort after N game years and start on a new map (user floated 1000, depending on map size).

## Music (subagent research, 2026-12-08; verify each licence on its page before use)
- No official permission found for streaming Dwarf Fortress music. To ask: toadyone@bay12games.com, info@kitfoxgames.com.
- Candidates: Alexander Nakarada (CC BY 4.0), Scott Buckley (CC BY 4.0), RandomMind on OpenGameArt (CC0, unverified).
- 2026-12-08: Nakarada tracks downloaded to music/ (not in git), credits in music/CREDITS.md; put the credit in a
  Twitch panel before streaming. Scott Buckley's site refused automated requests: download by hand if wanted.

## Stream limit (user, 2026-12-08)
720p maximum.

## Rehearsal fort 1 (started 2026-12-08)
Blank rulebook and notebook. Wipe runs/overseer/ before going live.
