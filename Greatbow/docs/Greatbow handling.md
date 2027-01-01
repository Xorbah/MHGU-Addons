# Guild Greatbow handling and damage trials

**Keep the two builds experimental.** The faster handling helped against Rathian and cost shots against Diablos. Adding damage improved the net rate against Rajang and Rathian, but the overall gross damage rate was nearly identical to the baseline. All 27 matched hunts ended in three faints, so there are no clear times.

## Two stages

The first 18 hunts compared the current precision build with the handling changes at identical power. Only after that comparison finished did the second stage add a separate damage build and run nine more hunts. Each row below represents three independent solo High Rank attempts, except the pooled rows which cover nine each.

| Monster | Build | Starts | Interrupted | Hits / shots | Gross HP/min | Net HP/min | Hunter HP lost/min in combat |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rajang | Baseline | 15 | 5 | 4/9 | 17.5 | 17.5 | 205.2 |
| Rajang | Handling | 13 | 5 | 2/6 | 14.1 | 14.1 | 199.6 |
| Rajang | Handling + damage | 21 | 11 | 5/10 | 30.8 | 30.8 | 194.8 |
| Rathian | Baseline | 35 | 10 | 12/24 | 45.4 | 21.9 | 137.9 |
| Rathian | Handling | 35 | 10 | 13/23 | 67.4 | 44.0 | 166.6 |
| Rathian | Handling + damage | 27 | 15 | 8/12 | 70.5 | 63.5 | 164.6 |
| Diablos | Baseline | 19 | 1 | 16/18 | 59.4 | 59.4 | 180.2 |
| Diablos | Handling | 14 | 4 | 7/10 | 28.9 | 28.9 | 195.4 |
| Diablos | Handling + damage | 13 | 4 | 6/9 | 25.9 | 25.9 | 183.1 |
| All | Baseline | 69 | 16 | 32/51 | 40.8 | 31.4 | 167.4 |
| All | Handling | 62 | 19 | 22/39 | 39.0 | 30.2 | 182.5 |
| All | Handling + damage | 61 | 30 | 19/31 | 40.7 | 38.6 | 179.3 |

Gross damage includes every observed loss of target HP, including incidental damage. Net damage subtracts monster healing. Both use full elapsed time including travel and camp. Hunter HP loss uses time alive in the monster's area and includes lethal hits. A hit means one or more contacts with the quest target from one release. Interruptions are observed hunter reactions during a plant or draw. Some plants ended without a recorded reaction or launch.

## What the results support

- **Rajang** showed a higher net rate in the damage follow-up. The baseline landed four hits in one run and zero across the other two. A few good shots strongly influence these results.
- **Rathian** had the largest net gain. She also recovered much less HP in the follow-up. The higher damage build landed eight shots across three hunts, down from 13 with handling alone.
- **Diablos** had the strongest result with the original handling. The damage follow-up included one hunt with a single interrupted plant and no shots. It remains in the totals.
- **Overall**, the baseline monsters recovered 698 HP versus 134 HP with the full adjustments. The net increase from 31.4 to 38.6 HP/min cannot be attributed to the damage multiplier alone. The difference in gross rate was under 1%. Test the faster pivot and shorter recovery separately against Diablos before adopting the package.

## Timing and power

| Setting | Baseline | Handling | Handling + damage |
| --- | ---: | ---: | ---: |
| Normal plant + pull, 30 Hz ticks | 24 + 120 | 24 + 120 | 24 + 120 |
| Plant after a roll, ticks | 24 | 14 | 14 |
| Standard recovery, ticks | 32 | 24 | 24 |
| Recovery after Perfect Brace, ticks | 24 | 18 | 18 |
| Perfect Brace timing window, 60 Hz frames | 15 | 15 | 15 |
| Follow-up protection, frames | 36 | 54 | 54 |
| Maximum pivot speed | 15 deg/s | 18 deg/s | 18 deg/s |
| Standard / precision motion values | 180 / 185 | 180 / 185 | 207 / 228 |
| Overdraw / exhausted motion values | 190 / 132 | 190 / 132 | 219 / 132 |

These are the tested Guild Petrified Greatbow settings. The normal cycle remains 4.8 seconds. A committed ground roll opens a 45-frame opportunity, about 0.75 seconds. The shorter planting animation saves ten ticks, about 0.33 seconds. The hunter remains locked during both phases. Perfect Brace already retained charge progress. It still permits only one additional stagger block and does not erase HP damage. Pivot range remains 35 degrees to either side. The damage build rounds the precision bonus to the nearest integer and preserves a separate overdraw reward with strain falloff.

Native checks covered the roll window, interruption, timing at both Brace boundaries, buffered replant, recovery and the full pull under lock. Feedback tests checked 30, 60 and 120 fps. In 181 live pulls with multiple position samples, the recorded hunter root never moved at the recorder's whole-unit resolution. Five pulls showed a small adjustment as the tip settled in the first four draw ticks. Maximum observed tip displacement was 0.313 units on baseline, 0.120 with handling and 1.689 with added damage. No later tip movement was observed. These are sampled coordinates, not a frame-by-frame review of boot geometry.

## Controls and exclusions

All three builds used disposable saves, Guild style, the same Arts, level 3 Petrified Greatbow, level 4 Rathalos S gunner armor and 50 Power Coatings Lv1. The test hunter used the same per-monster tactics across builds. Rajang and Rathian used the revised defense, Diablos used the earlier defense. Targets were free to move. HP rolls, attack sequences, travel, concurrent client load and frame pacing varied. The follow-up was run after the first stage, without matched random seeds.

Before the matched series, three baseline startup checks rejected a file four bytes larger than the old reader limit. After correcting the reader while preserving exact image checks, both arms started fresh with the same module. Two handling pilot hunts ended in three faints and one pilot timed out in camp. No pilot entered the matched results.

Two damage runs timed out in camp. A separate Rathian run ended in three faints after firing two uncoated arrows and removing six net HP in 647.4 seconds. All three were replaced for the controlled comparison. Counting that uncoated run as well would lower the pooled damage build's net rate to 33.2 HP/min. See the [handling records](Greatbow%20handling.json) and [damage records](Greatbow%20force.json).

## Reproduction

The native builder accepts the experimental profiles `precision`, `handling` and `force` with `--greatbow-balance`. Build Greatbow Feedback with `GB_GUILD_TRIALS=1` for the pinned images. Other builds retain the existing defaults. The private capture folders, game files and saves are excluded from the repository. Run these commands from the Greatbow directory with the matching capture folders.

```sh
python -B tools/audit_greatbow_handling.py <handling-captures> handling.json
python -B tools/audit_greatbow_handling.py <damage-captures> force.json --force
python -B -m unittest discover -s tests -p 'test_*.py'
```
