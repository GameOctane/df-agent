# Prior art (checked 2026-12-07, READMEs and repo metadata only; nothing was run)

Decision (proposed): write our own small core; borrow the headless Docker recipe.

| Project | License | Platform stated | Use to us |
|---|---|---|---|
| alexanderolvera/dfhack-mcp | ISC | Linux Docker harness (DF 53.15) | Headless recipe in docker/; Lua queries as reference |
| GordonMohrin/df-llm-helper | Unlicense | Tested on Windows only | Closest design (in-game rules, LLM on events); borrow ideas |
| thegaryleonard/DF-AI-Steam-edition | Zlib | Windows releases only | Strong rule bot; a Linux build would be a C++ porting job (untried) |
| zafety-vibin/DF-AI | MIT | Windows only (MSVC plugin) | Not usable as is |
| SpaceisbigSoft/DorfOverseer | none | Windows | No license, cannot reuse code |
| ma9o/df-llm | none | Tested on macOS/CrossOver | No license |
| zerone0x/df-ai-exp | not checked | Linux text mode | Reports a floating point exception headless |
| Dicklesworthstone/dwarf_fortress_mcp | MIT | early scaffold | Too early and heavy |

Versions: DF Classic 53.17 (free, Linux) + DFHack 53.17-r1, both released 2026-11-09.

## Headless notes (from alexanderolvera/dfhack-mcp docker/README.md)
- Needs Xvfb with Mesa; the dummy SDL driver and PRINT_MODE:TEXT stall save loading.
- Container needs `--security-opt seccomp=unconfined` (DFHack calls personality()).
- Saves must be compressed (world.sav).
- Saves are loaded by a Lua script that simulates title screen clicks.

## Lessons from an earlier MCP session (DF 53.16, Windows)
- Manager orders need `validated=true` or they never start.
- Blueprints: `f` is a cabinet in build mode; `h` is a dining hall zone; hospital is `m{location=hospital}`.
- Beds and wells will not place on grass.
- The game crashed right after iron orders were queued and force-validated (cause unconfirmed).
- Squads were only formed through the game UI.
- A narrow command allowlist worked well; one script with fixed subcommands covered management.
