# Greatbow post-shot evasion against High Rank Diablos

**Post-shot damage fell, but the six new hunts did not establish a survival benefit.** The test hunter encountered fewer charges at launch and dealt less damage per minute. Keep the new controller optional until it has faced more incoming charges.

## Live results

Six new solo Guild hunts used the same quest 1002, isolated saves, gear, Power Coating, Hunter Arts, native weapon and feedback binaries as the six [calibrated release hunts](Greatbow%20release%20timing.md). Diablos moved freely. No hunts were excluded. The earlier and later groups had different monster behavior and starting HP. The letters identify runs within each group, not matched encounters.

| Measure | Previous controller | New controller |
| --- | ---: | ---: |
| Complete two-second observations | 38 | 28 |
| Mean hunter HP lost after firing | 18.95 | 5.39 |
| Shots followed by any HP loss | 14/38 | 8/28 |
| Shots followed by a heavy hit | 10/38 (26.3%) | 3/28 (10.7%) |
| Heavy hits before 0.6 seconds | 5 | 1 |
| Shots during charge motions | 13 | 4 |
| Heavy hits after those shots | 10/13 | 1/4 |
| Hunter HP lost per same-area minute | 160.8 | 159.1 |
| Plants / launches / hits | 41 / 38 / 34 | 33 / 29 / 25 |
| Interrupted draws | 3 | 4 |
| Precision / ordinary releases | 34/35 (97.1%) | 25/27 (92.6%) |
| Median observed plant to ready | 3.609 s | 3.609 s |
| Median observed plant to launch | 3.687 s | 3.703 s |
| Shots per quest minute | 0.744 | 0.629 |
| Shots per same-area minute | 1.865 | 1.584 |
| Confirmed direct damage per quest minute | 54.5 | 34.7 |
| Confirmed direct damage per same-area minute | 136.52 | 87.41 |
| Ordinary direct damage per quest minute | 50.77 | 29.47 |
| Median confirmed hit | 51 | 51 |
| Quests cleared | 0/6 | 0/6 |

A heavy hit is a single sampled loss of at least 30 HP. A faint ends the observation. The sixth shot in hunt E lacked a complete two-second observation and contributes only to firing and damage totals. Same-area minutes count time spent in the same area as Diablos. Direct damage includes verified Art contacts and excludes 150 separate burst damage in each group. The new group had 6 HP of additional unassigned damage.

| New hunt | Shots | Hits | Shots during charges | Heavy hits after firing | HP lost after firing | Direct damage |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 4 | 4 | 0 | 0 | 0 | 242 |
| B | 6 | 5 | 1 | 1 | 32 | 346 |
| C | 5 | 5 | 1 | 2 | 115 | 231 |
| D | 6 | 4 | 1 | 0 | 3 | 171 |
| E | 7 | 6 | 1 | 0 | 1 | 559 |
| F | 1 | 1 | 0 | 0 | 0 | 51 |

## What the hunter did

The previous hunter reserved a sideways roll for some incoming charges. Five heavy hits arrived before the normal roll boundary at recovery tick 18. The new controller estimates closing and lateral speed from recent observations. When contact threatens before the roll is available, it requests an early Recoil Step. Otherwise it tracks the approach and times a lateral roll to the closing distance. It stops on a new plant, hit reaction, area change, lost observation, changed attack or expired window. It uses ordinary controller inputs.

The four live charge motions were distinct.

- In hunt B, Diablos was moving away. The hunter saved stamina and took no damage.
- In hunt C, Diablos was closing from 1,332 units. The step executed but the hunter lost 73 HP after 0.281 seconds.
- In hunts D and E, Diablos was close and nearly stationary at launch. The game registered a step followed by a sideways roll about one second after firing. Neither window showed damage.

Both remaining heavy hits came from close-range motion `(7, 0)` at distances of 322 and 469 units. The hunter lost 32 HP each time despite stepping back. The next trial should include more closing charges and check this close-range attack separately. The new group had only one launch that the previous controller's replay flagged for an incoming charge. That one still led to a heavy hit. These results cannot establish how much of the observed improvement came from the controller.

Replaying only the first eligible decision on the 13 previous charge observations produced six immediate step choices and seven tracking choices. Three of the seven earlier plans to reserve a roll switched to an immediate step. This replay tests decisions only. No replay outcomes are included in live results.

## Controls and verification

The unchanged 108-tick build retains the 3.6-second draw, movement lock, recovery and damage. The audit checked the existing native lock tests at both relocation addresses and the 24 fixed damage cases. All 33 new sampled pulls had zero hunter root drift. Hunt C showed a maximum tip adjustment of 0.0547 game units at the first pull marker. No drift was measured after that marker.

The recorder reads the global contact count and Art counters separately. In hunt B the Art counter advanced one sample before the first global contact. The audit now accepts that split only when both edges are verified on the same shot within 0.18 seconds, with the correct Art, motion and contact count. The HP drops of 68 and 36 coincided with the global contacts. The previous report reproduced byte for byte.

The [audit data](Greatbow%20post-shot%20evasion.json) includes per-shot responses, release timing, HP losses and build identifiers. Select `guild_recorder(folder, 1002, arm="Evade108")` with the existing `draw108` trial. The public installer and default controller are unchanged.

```sh
python -B tools/audit_greatbow_evade108.py <diablos-release108> <diablos-evade108> <diablos-draw108>/draw108/validation.json <diablos-power>/power/validation.json report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
