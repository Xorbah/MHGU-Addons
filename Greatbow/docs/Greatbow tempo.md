# Greatbow firing frequency and engagement distance

**The hunter fired more often and landed more shots, but still failed all six hunts.** Direct damage per quest minute rose from 20.9 to 40.6 on the same weapon build. A higher hit rate, more releases in combat and two 153 HP tail-group hits in hunt F all contributed. The median hit stayed at 51 HP. The new controller remains optional.

| Six solo High Rank Diablos hunts each | Power control | Tempo trial |
| --- | ---: | ---: |
| Plants / releases / hits | 23 / 21 / 15 | 31 / 26 / 23 |
| Shots per quest minute | 0.460 | 0.684 |
| Shots per same-area minute | 1.261 | 1.702 |
| Hit rate | 71.4% | 88.5% |
| Precision releases | 18 / 21 | 25 / 26 |
| Direct damage | 954 | 1,542 |
| Direct damage per quest minute | 20.9 | 40.6 |
| Direct damage per same-area minute | 57.3 | 100.9 |
| Median individual net damage per quest minute | 16.5 | 36.5 |
| Hunter HP lost per same-area minute | 167.6 | 176.2 |
| Mean hunter HP lost within two seconds of release | 18.45 | 25.54 |
| Interrupted draws | 2 | 5 |
| Clears | 0 / 6 | 0 / 6 |

The six new hunts lasted 38.0 minutes combined versus 45.7 for the control. Both groups ended on the third faint every time. The 35% gain in shots per same-area minute helps account for unequal travel and hunt lengths. It does not establish a clear-time improvement. One control shot lacked a complete two-second post-shot sample. No new hunts were excluded.

## Positioning

The hunter planted inside the 750–1,750 target band on **30 of 31** attempts, compared with **22 of 23** in the control. Median plant distance moved from 1,142 to 1,104. The fraction of ground-level time spent in that band barely changed, from 39.3% to 40.5%. Ready time in the band fell from 24.7% to 18.6%. The hunter spent just 6.9 ready seconds too close, down from 24.7, but spent 177.3 ready seconds too far away, up from 154.1.

The target could move during the draw. Both groups released 14 arrows in the band. The new hunter landed 12 of those, all seven released closer than 750, and four of five beyond 1,750. With only six hunts per group, those figures support further testing of distance thresholds. They do not show that maintaining the middle distance caused the damage gain.

## Which shots were worth taking?

| Trial opening | Plants | Releases | Hits | Hunter hurt during plant or draw | HP lost within two seconds of release |
| --- | ---: | ---: | ---: | ---: | ---: |
| Regular recovery | 10 | 8 | 8 | 3 | 394 |
| Earlier recovery | 7 | 7 | 5 | 2 | 259 |
| Extended range | 3 | 1 | 1 | 2 | 9 |
| Settled turn | 5 | 4 | 3 | 4 | 1 |
| Other | 6 | 6 | 6 | 1 | 1 |

Regular and earlier recoveries accounted for 653 of the 664 post-shot HP lost. The settled-turn openings cost little after release, but the hunter was hurt during four of five commitments. Extended range produced only one release from three plants. The next comparison should preserve firing opportunities while testing how soon the hunter can safely leave an attack lane after a recovery shot. Keep damage and commitment unchanged.

Across 31 sampled pulls, hunter root displacement was zero. Two draws showed a small horizontal change in the tip's reported position between tick zero and the first later observation. The maximum was 0.1195 game units. Height stayed constant in those cases and no further displacement was measured after tick zero.

| Trial hunt | Quest seconds | Plants | Releases | Hits | Net Diablos HP lost |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 425 | 6 | 5 | 4 | 202 |
| B | 372 | 6 | 5 | 3 | 142 |
| C | 306 | 1 | 1 | 1 | 89 |
| D | 414 | 5 | 5 | 5 | 306 |
| E | 454 | 8 | 6 | 6 | 398 |
| F | 309 | 5 | 4 | 4 | 408 |

## What changed in the test hunter

The optional `Tempo` controller inherits the [Power trial](Greatbow%20power.md) hunter's predictive aiming, healing, evasion and hold sequence. It closes long gaps with short, repeated stick inputs and backs away diagonally when too close. Once a shot is available, it can skip the extra positioning step.

Six attack recoveries can qualify 0.2 to 0.5 seconds earlier if Diablos has slowed down. The hunter can also plant on a settled turn at 950–1,850 units with at least 70 HP, enough stamina, the expected coating and seven seconds since the last commitment. It retains the previous earliest start for the double swing and the attack that sometimes precedes a dig. It uses ordinary controller inputs and cannot move a planted hunter.

## Controls and measurements

The baseline consists of the six validated Power hunts. The new hunts used the same experimental native and Feedback binaries, solo Guild style, level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, Arts and 50 Power Coatings Lv1. All runs used isolated saves and freely moving High Rank Diablos in Village quest 1002. Both groups have the same 24-tick plant, 120-tick draw and movement lock. Standard full-draw and precision motion values remain 190 and 195. No weapon or installer changes were made.

* Quest rates include travel and returns from camp. Same-area rates use the time the hunter and Diablos shared an area. Groups were not matched by monster behavior or starting HP.
* Distance is measured horizontally in game units. The target band of 750–1,750 is a positioning goal for this experiment. It is not a new damage or critical-range rule. Plant distance uses the first native draw counter increment. Release distance uses the launch counter.
* The ground-level sample includes the living hunter and Diablos in the same area, within 145 units of elevation, excluding digging motions and sample gaps above 0.45 seconds. Ready time also requires 35 HP, 380 stamina, a drawn weapon, an eligible action and no active shot cycle. Reaching a firing position and immediately planting reduces the time counted as ready.
* An early release opportunity means the hunter began the plant sooner after a monster attack. The draw itself always runs at the existing speed. A decision qualifying both earlier and at a different distance is counted as earlier. A settled-turn decision must match a native plant within 1.2 seconds.
* Post-shot damage counts hunter HP decreases in the next two seconds, including recovery and any subsequent action. A hit counts only when the projectile contacts Diablos. The audit pairs launch, contact, observed motion and immediate monster HP loss.

The [audit data](Greatbow%20tempo.json) includes individual shots, distance bands, controller hashes and exclusions. To reproduce, select `guild_recorder(folder, 1002, arm="Tempo")` with the pinned Power build and part observer, then run the following commands against the local captures.

```sh
python -B tools/audit_greatbow_tempo.py <diablos-power> <diablos-tempo> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
