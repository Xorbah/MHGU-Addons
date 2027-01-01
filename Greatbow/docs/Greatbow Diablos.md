# Greatbow against High Rank Diablos

**Keep the current pivot, recovery and Brace rules.** Neither isolated handling change increased firing opportunities in these hunts. The two experimental protection rules had no confirmed activations in the matched comparison. The results do not justify passive hyper armor, and they do not establish that a well-timed heavy Brace would be ineffective.

## Isolating the changes

Six solo hunts per build used the same automated Guild hunter against freely moving Diablos in quest 1002. All 30 ended on the third faint. The test measures performance before failure. There are no clear times or player-controlled runs here.

| Build | Plants | Shots | Hits | Shots per plant | Hits per shot | Net HP/min | Same-area HP/min | Hunter HP lost/min in combat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 31 | 23 | 18 | 74.2% | 78.3% | 33.1 | 84.6 | 194.4 |
| Faster pivot only | 22 | 16 | 11 | 72.7% | 68.8% | 17.4 | 44.4 | 190.5 |
| Shorter recovery only | 26 | 19 | 15 | 73.1% | 78.9% | 22.1 | 58.7 | 176.3 |
| Passive stagger protection only | 34 | 27 | 20 | 79.4% | 74.1% | 35.1 | 84.1 | 180.0 |
| Heavy Perfect Brace only | 27 | 23 | 15 | 85.2% | 65.2% | 27.4 | 68.5 | 171.6 |

The pivot build turned at 18°/s instead of 15°/s within the same ±35° arc. The recovery build shortened ordinary shot recovery from 32 to 24 ticks and Perfect Brace recovery from 24 to 18. Both retained the 24-tick plant and 120-tick pull at 30 Hz, including after evasion. Standard, precision and exhausted motion values stayed at 180, 185 and 132. Across 139 pulls with repeated samples, 134 showed turning. Maximum measured hunter root displacement was zero and the largest tip displacement was 0.4916 game units.

Shot completion stayed within 1.5 percentage points across the first three builds. The faster pivot group began nine fewer draws than baseline and missed five of 16 shots. Shorter recovery reduced observed incoming damage per minute, but produced four fewer shots. The small sample, varying monster behavior and different health rolls leave the size and direction of the underlying handling effects uncertain.

## What stopped the draw?

Of 79 plants in the first three groups, 58 fired, 19 ended in a confirmed reaction and two could not be classified. Five stops were possible candidates for the one-hit passive guard. Nine involved other pull reactions, seven with reaction 25 and two with reaction 6. Two more ended in faints, two followed a Perfect Brace, and one occurred while planting. These are observed stops. The recording cannot establish that preventing a stop would have produced a hit.

The passive build allows one nonlethal ordinary stagger or gust during the pull. A paid Brace has priority. The heavy variant independently adds reaction 25 to the first 15 native frames of a paid Brace during the Guild pull. It grants no automatic protection or damage immunity. Six of the seven reaction-25 interruptions in the first three groups followed a recent Brace input. Recorder timestamps cannot establish eligibility inside the native window.

Each defensive group recorded ten ordinary Perfect Braces. No passive save or newly protected heavy Brace was confirmed in the matched hunts. The passive group's pooled net rate was slightly higher, but its median hunt rate was 29.1 HP/min against 32.0 at baseline. The added protection cannot explain that difference. The next useful measurement is how often the hunter reaches a safe firing position after a charge or burrow, and how many of those openings it uses.

## Separate close-range check

Three additional hunts used the heavy Perfect Brace build and a more aggressive approach. With Power Coating ready, enough stamina and Diablos above ground, the hunter closed to within 620 game units to plant. Two camp setup failures were replaced. These hunts used a different positioning policy and are excluded from the table.

The hunter released seven of 16 plants. Nine were interrupted, including three faints and six ordinary reactions. All three hunts ended in three faints. The three Perfect Braces were ordinary, and no reaction-25 interruption or block was recorded in these runs. The close-range check exposed the cost of unsafe planting without resolving the value of the heavy Brace. Native checks cover the last eligible frame, the next frame, stamina, phase and style.

## Conditions and reproduction

The test used isolated saves, a level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, 50 Power Coatings Lv1 and the same Arts and control policy. The first three builds rotated order across six permutations. The two defensive groups ran afterward. Monster health, attack sequences, game timing and travel varied independently. Net HP/min pools monster HP removed over total quest time. Same-area rates restrict time to shared areas. Two camp preparation failures and one recovery hunt with two uncoated shots were replaced. Those shots removed 193 HP and are listed in the [audit data](Greatbow%20Diablos.json).

Build the experimental profiles with `--greatbow-balance` using `precision`, `pivot`, `recovery25`, `guard185` or `steadfast`. The matching Feedback builds use `GB_GUILD_TRIALS=1`. The audit checks the actual native and Feedback hashes, controller, quest, equipment, coating and recorded recovery. The private game files, capture directories and saves stay outside the repository.

```sh
python -B tools/audit_greatbow_diablos.py <matched-captures> report.json --close <close-captures>
python -B -m unittest discover -s tests -p 'test_*.py'
```
