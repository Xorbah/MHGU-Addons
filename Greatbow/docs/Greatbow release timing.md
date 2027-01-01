# Greatbow precision timing against High Rank Diablos

**The recalibrated test hunter earned precision on 34 of 35 ordinary shots, up from 19 of 29.** The game still requires a 3.6-second planted draw and uses its original seven-tick precision window. All six new hunts ended on the third faint.

## What changed

The optional `Release108` test hunter changes how long it holds R. The 24-tick plant leads into an 84-tick pull that traverses 120 animation markers. The old controller interpreted every remaining marker as a full tick. It could leave long overlapping presses active after the bow was ready. The new controller counts actual remaining ticks, caps renewals at 14 rendered frames and sends its last five-frame pulse if it observes two ticks remaining. It stops renewing at one tick. The start input, aiming, movement, opening selection, defense and Hunter Arts use the same policies as the [previous trial](Greatbow%20draw.md).

The comparison uses six previous and six new live solo Guild hunts on quest 1002. Diablos moved freely. Each hunt used an isolated test save, the same gear, Arts and Power Coating, and the same native and feedback binaries. No runs were excluded. The trial changes neither the player controls nor the public installer.

## Results

| Measure | Previous timing | Calibrated timing |
| --- | ---: | ---: |
| Precision / ordinary releases | 19 / 29 (65.5%) | 34 / 35 (97.1%) |
| Confirmed late / other missed precision | 8 / 2 | 1 / 0 |
| Median observed plant to ready | 3.625 s | 3.609 s |
| Median observed plant to launch | 3.852 s | 3.687 s |
| Plants / releases / hits | 32 / 30 / 23 | 41 / 38 / 34 |
| Hit rate including Arts | 76.7% | 89.5% |
| Interrupted draws | 2 | 3 |
| Shots per quest minute | 0.655 | 0.744 |
| Shots per same-area minute | 1.605 | 1.865 |
| Ordinary direct damage per quest minute | 30.34 | 50.77 |
| All confirmed direct damage per quest minute | 30.3 | 54.5 |
| All confirmed direct damage per same-area minute | 74.37 | 136.52 |
| Median individual hunt direct damage per quest minute | 20.7 | 49.6 |
| Median confirmed hit | 51 | 51 |
| Hunter HP lost per same-area minute | 165.0 | 160.8 |
| Mean HP lost within two seconds of launch | 7.45 | 18.95 |
| Clears | 0 / 6 | 0 / 6 |

Precision counts ordinary releases regardless of whether they hit. The native precision motion value is 195, compared with 190 for a normal full draw. A ready sample at tick seven or later confirms a late release. The single late shot in hunt A reached tick ten. Two previous misses lacked a conclusive ready sample. Wall-clock timing includes sampling variation. The new group reached readiness 39 times and launched 38 times.

| New hunt | Precision / ordinary | Hits / all releases | Confirmed direct damage | Damage per quest minute |
| --- | ---: | ---: | ---: | ---: |
| A | 4 / 5 | 4 / 5 | 244 | 34.2 |
| B | 6 / 6 | 6 / 6 | 497 | 65.0 |
| C | 7 / 7 | 7 / 7 | 688 | 76.4 |
| D | 4 / 4 | 5 / 5 | 320 | 29.1 |
| E | 7 / 7 | 8 / 9 | 790 | 110.0 |
| F | 6 / 6 | 4 / 6 | 242 | 26.6 |

The new hunter dealt 2,592 confirmed ordinary damage and 189 confirmed direct Art damage. The previous group dealt 1,390 ordinary damage and missed its only Art. The same conservative rule applies to both groups. A piercing shot needs simultaneous HP drops for every contact. In hunt D, Diablos lost 165 HP across five Siegebreaker contacts, but four drops appeared one sample later. The hit counts and its damage is excluded. The new group's 3,098 net HP loss includes 150 separate burst damage and 167 HP unassigned to confirmed direct or burst damage.

The increase in damage per minute is too large to attribute solely to the five-point precision bonus. The hunter fired more often, hit more often and struck different body parts. Removing the highest-damage hunt from each group gives 22.7 and 45.4 confirmed direct damage per quest minute. These are small samples with different monster behavior. They cannot establish competitive balance.

## Lock and recovery

The controller issued 1,162 verified R renewals. The original native validation covered the 108-tick movement lock at two relocation addresses and all 24 damage fixtures matched the Power build. The hunter's root stayed fixed on all 41 sampled pulls. In hunts A and C, the tip shifted by 0.1269 and 0.1192 game units respectively between the initial pull marker and subsequent samples. Maximum measured drift after marker zero was zero. No movement or weapon code changed.

The hunter took damage within two seconds of firing on 14 of 38 complete observations, up from 7 of 29. Heavy hits increased from four to ten. Review the exposed releases and test defensive decisions after firing before changing damage or the draw again.

## Reproduction

The [audit data](Greatbow%20release%20timing.json) records both cohorts, build identifiers, shot outcomes and sampled timing. Use the optional `draw108` build with `guild_recorder(folder, 1002, arm="Release108")` in the private hunt harness. To verify the local captures, run the following commands.

```sh
python -B tools/audit_greatbow_release108.py <diablos-draw108> <diablos-release108> <diablos-power>/power/validation.json report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
