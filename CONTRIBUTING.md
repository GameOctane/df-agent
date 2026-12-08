# Contributing

- The game only changes through the Lua in `scripts/`. Add new abilities there as named actions.
- The overseer gets facts, never advice on how to play.
- A decider gets a summary and returns actions. Keep game details out of it.
- A command reporting success is not proof. Check in the game that the thing happened.
- Show only what a player could see (no hidden creatures or tiles).
- Never commit game files or secrets. The only save in the repo is the test embark, `saves/egenber/`.
- Do not use Claude's outputs as training data without checking Anthropic's terms.
