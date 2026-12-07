# Curve balls: what could be triggered (DF/DFHack 53.17, headless, one try each, 2026-12-07)

| Event | Command | Observed |
|---|---|---|
| Strange mood | `strangemood --force --id <idle citizen>` | Worked: a dwarf withdrew from society |
| Food rot | `deteriorate now food` | Worked, harshly: fort's food 148 -> 0 in one call |
| Migrants | `migrants-now` | Worked in the older Dreamfort (+9). Needs one natural wave first |
| Caravan | `force Caravan` | Worked: merchants and liaison arrived |
| Rain | `weather rain` | Worked (state set) |
| Wildlife | `force Wildlife` | New animals on the map; none seen visible yet. `all` also adds cavern creatures |
| Megabeast | `force Megabeast` | No beast announced on a day-one fort. Cause unknown |
| Siege | not tried | Not in `force`'s event list; still open |
