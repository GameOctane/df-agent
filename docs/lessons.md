# Lessons learned

Written 2026-12-10, a few hours into the first fort of the live stream. Most of these come from one pilot
fort and short throwaway tests, so read them as leads rather than proof.

## The model

- **A small model sees a refusal and still repeats it.** It asked for a bed again and again while being told
  "needs bed". Having the information is not the same as connecting it.
- **Rethinking works better than reacting.** The first rulebook rewrite, with no drink left, worked out that
  it needed a still and had plump helmets to use. Nobody had said so. The same rewrite got a rule backwards
  ("when drink is above 5, build a still"). We left it for it to find.
- **A rulebook runs in order.** A first step that cannot be done (a well with no blocks) holds up the next
  one (a still) that could be.
- **Reading is the slow part.** Without a GPU, most of a five-minute decision is the model reading its prompt.
  Every extra line about nine dwarves' feelings is time on every turn.
- **One order a fortnight is very little.** A player pausing the game would give several.

## Being fair to it

"No hints" only works if it also is not given less than a player gets.

- It could not see ghosts, wandering animals, water, or what each dwarf was doing. A viewer could.
- Our menus had their own headings. It went looking for "well" under constructions, did not find it, and
  built a staircase instead. The menus now use the game's own headings and names, read off its screen.
- Our word for a missing thing ("wood") was not the game's ("logs"). Use the game's.
- A new fortnight's announcements reach its next move, but not a rulebook rewrite that happens in between.

## Telling it the truth

- Some actions reported success and did nothing. It then believed it had done them. Check that the game
  changed.
- Refused orders were counted as done ("you have done this 3 times"), and the refusal was not written in its
  notebook. Both fixed.
- "Needs a tool" accepted any tool, so jobs looked possible that were not.
- In the pilot, every miner died and nothing said that nobody could dig. Say who is left to do what.

## Running it

- **Test on a copy.** `scripts/` is mounted into the running game, so an edit is live at once. Build and try
  changes in a second container (`DF_NAME=df-dev`).
- **Restart only the part that changed.** Restarting the video feed alone is a 15 to 30 second blip. The
  overseer can be restarted just after a checkpoint so nothing replays.
- **Never record a test from the live game with `overlay.py`.** It stops the live capture.
- **Watch memory, not only CPU.** Ollama's prompt cache grew to 8 GB and filled RAM and swap.
  `LLAMA_ARG_CACHE_RAM=1024` caps it.
- **One slow loop can hide in "look".** Searching every level for water took 23 seconds; searching the levels
  near the dwarves takes under 4.
- **Mentioning a GitHub organization emails nobody.** The off-air alert assigns a person.
- **Process names bite.** `pkill -f` with a loose pattern also matched the shell that ran it.

## Stream and viewers

- A box drawn over the game to show the choices covered a quarter of it. It now takes turns in the side panel.
- Showing every choice repeated "dig a 3x3 room" five times and read like a stuck model. Group them.
- News is written when a two-week stretch ends, so newcomers can walk in before they are announced.
- A spam bot turned up on the first night. Have AutoMod on before going live.

## Not built or not yet seen

- Work orders: the game never approved one in tests, so they were taken off the menu.
- Visitor petitions and talks with the outpost liaison.

The first year-end review and chronicle chapter ran on the live fort and published on their own:
[the practice fort, year 1](memorials/practice/fort-001-year-1.md).

## The second restart

An audit with three agents found that much of what misled the model was ours, not the model's: a dwarf made a
miner never took a pick, smoothing a room twice carved its walls open, and orders that could never happen
reported success. We fixed them, set the rulebook and notebook aside, and started again. Test that an order
changes the world, not only that it returns "ok".

## The third fort (what the first starved fort taught us)

Three dwarves starved in year two with 172 seeds in the stores and about 50 raw fish. Checking the log:

- **It never found what it did not know to look for.** The farm plot is under build > workshops > farming, and
  the fishery sits in the same submenu. It reads one menu level at a time and only opens menus it already has an
  idea for. A player sees every building name on one list. We now show an index of the build menus in the
  game's own words. In a replay of the failure day it went from "dig" (0 of 2) to "lay a 3x3 farm plot" (2 of 2).
  It did not help with the fishery: you cannot look for what you do not know exists.
- **A rulebook can switch the model off.** Between days 168 and 419 it was asked for 10 orders while rules and
  procedure steps gave 24, mostly "make wooden bucket", while drink sat at 0. When drink or food is 0 it is now
  asked as well, and a rule or step that has run 3 times with its number no better is held.
- **Our own instructions disagreed.** The opening said "one action at a time", the end said up to three
  orders. They now say the same thing in the same words.
- **A fresh fort is a coin flip on one review.** The previous fort survived five years because at one review it
  wrote "when food is below 10, lay a farm plot". This one wrote a bucket plan instead. Test changes by replaying
  the failure moments with and without them, not by starting over and hoping.
- **"Idle" is not the same as "nothing to do".** About 9 of 14 dwarves hunted vermin and 2 to 5 had no job, all
  for hours, because the only orders queued could not be carried out.
