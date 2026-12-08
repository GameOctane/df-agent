# Clueless overseer: results

Tests from 2026-12-07 on the Egenber save, on a server with no GPU (Ollama limited to 4 cores).
Small samples: most are one run or three tries. Read them as leads, not proof.

## Do the actions do anything? (random choices, no model)
21 turns of 7 days: rooms dug, workshops finished, drink brewed, a farm plot laid.

## Fort 1: `qwen3:8b`, one game year
- 8 dwarves alive, 9 died. The deaths recorded in the notebook were hunger.
- Spent months on furniture. Drink reached 0 around day 141; no still until day 268, after the first death.
- Its only farm plot was outdoors, where our code never set a crop.
- Its own lesson: "Prioritize food and water over building and decoration. Hunger and thirst are the
  fastest ways to lose dwarves. Ensure a steady supply of raw food and water by耕" (cut off).
- Decisions took about 1.5 to 4 minutes.

## Model comparison, first wording (one try each)
| Model | Fresh start | Drink almost gone, no still | Plan after a thirst death | Seconds per answer |
|---|---|---|---|---|
| `qwen3:8b` | bed | bed | still fifth, after a bed | 67-74 |
| `gemma4:12b` | gather | gather | still third, bed last | 110-153 |
| `gpt-oss:20b` | fell trees | kitchen | no still | 70-275 |
| `phi4-mini` | fell trees | bed | still last | 4-39 |

## What changed in what the overseer is told
- Food and drink have their own section, with last turn's numbers, "0 = none left", and thirsty and hungry counts.
- Removed the hint that dwarves like beds. Complaints still say so.
- Grief messages are no longer written down as lessons.

## Drink emergency, new wording (three tries each)
| Model | Built the still |
|---|---|
| `gemma4:12b` | 3 of 3 |
| `gpt-oss:20b` | 1 of 3 |
| `phi4-mini` | 1 of 3 |
| `qwen3:8b` | 0 of 3 (a bed every time) |

## Fort 2: `gemma4:12b`, with fort 1's notebook
- First attempt stopped after one turn (an outdoor farm plot on day 0) to apply the fairness fixes.
- Fairness rule: the overseer sees what a player would see. Farm plots now report what can be planted,
  and unexplored ground is no longer named soil or rock.
- A second attempt was stopped after two turns. The third ran the full year:
- **12 dwarves alive, 0 died** after 339 days (fort 1: 8 alive, 9 died).
- Underground farm on day 71, after an outdoor plot reported that nothing could be planted.
- No furniture. Dug 10 rooms, most of them unused.
- Drink fell steadily and hit 0 around day 140. The still came on day 254, despite 3 of 3 in the emergency test.
- Its own lesson: "I need to prioritize a consistent source of drink, as the still requires 'fermentable
  plants' which I haven't successfully gathered or processed yet; I must ensure I have a steady supply of
  both food and drink to prevent starvation or dehydration."
- Decisions slowed from about 3 to 6 minutes; the year took about 2.5 hours.

Not a clean comparison with fort 1: the model and the wording both changed. To measure learning,
run `gemma4:12b` with an empty notebook as well.
