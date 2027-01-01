# Diablos pre-plant positioning and predictive aim

**Keep Range optional and leave damage unchanged.** The hunter landed 17 of 21 shots, two more than Sight from the same number of releases. It also took more damage per minute and dealt less damage per hit. All six new hunts ended on the third faint. The result supports further work on targeting and survival, with no clear-time evidence for weapon tuning yet.

| Six solo High Rank hunts per group | Exit | Sight | Range |
| --- | ---: | ---: | ---: |
| Plants / releases / hits | 24 / 19 / 14 | 25 / 21 / 15 | 26 / 21 / 17 |
| Hits per release | 73.7% | 71.4% | 81.0% |
| Misses during burrow motions or underground | 5 | 3 | 1 |
| Releases inside 420 units | 0 | 4 | 4 |
| Average immediate damage per hit | 68.0 | 63.9 | 58.2 |
| Immediate damage per quest minute | 23.8 | 20.3 | 20.8 |
| Net monster HP lost per quest minute | 27.6 | 20.3 | 20.9 |
| Hunter HP lost per same-area minute | 171.9 | 165.4 | 181.8 |
| Releases followed by HP loss within two seconds | 5/19 | 12/21 | 8/21 |
| Average HP lost over those two seconds per release | 14.37 | 16.10 | 20.52 |
| Clears | 0 | 0 | 0 |

The new hunter dealt 990 immediate damage over 47.5 minutes. Four additional HP were unassigned. The earlier Exit group included a 150 HP Dragonstake burst in its net rate. Direct damage per minute excludes that burst. None of the new runs were excluded. Both the hunter root and planted tip had zero measured displacement across 26 sampled pulls. The 24-tick plant and 120-tick draw still take 4.8 seconds combined at 30 Hz. Weapon damage, pivot, movement lock and recovery are unchanged.

## What improved and what still failed

**Positioning.** All 15 step inputs showed movement. Eight were followed by a plant in the same opening, seven produced a release and five hit. The other seven movements had no matching plant in that opening. These counts cannot establish that stepping cost a shot. When the forecast differed from the initial range, it was closer to actual release range on seven of ten shots. Mean absolute error fell from 391 to 310 units on those ten. Four releases still happened at point-blank range.

**Weak points.** Fourteen releases had a matched pre-plant plan. Nine favored the tail, one a wing, two the stomach and two center aim. Of the 12 specific targets, 11 changed before the final aim sample and one lacked a late observation. Across all 21 shots the last recorded aim favored the stomach 13 times and center seven times. One had no late reading. Seventeen releases included a moving-joint correction during the final 30 draw ticks, and 15 of those hit. This does not establish how many would have hit without correction.

**Contact.** Part counters identified 15 of 17 hits. Only one matched the tail group, the same count as Sight. That shot in hunt E dealt 145 damage after the hunter switched its aim from tail to stomach. A late aim choice does not tell us which part the arrow crossed first. More contacts have yet to translate into reliable weak-point hits.

**Next test.** Compare actual release heading and the first part intersected on the way to the selected target. Check how often an exposed wing or shaft is still reachable in the last second and whether keeping a safe torso shot reduces exposure after firing. Keep the default Openings hunter and run any alternative separately.

## How the hunter chooses a shot

The optional `Range` hunter starts with [Exit](Greatbow%20exits.md) and reuses the joint and obstruction checks from [Sight](Greatbow%20sight.md). It leaves out Sight's burrow veto, which produced one false alarm in that trial. These comparisons measure the combined controller changes. They cannot isolate the effect of a single feature.

* Before planting, the hunter uses the head direction to estimate movement after a rush, emergence or double swing. It can take one short step per recovery, closing the gap, moving broadside or backing away diagonally. It checks the opening again before committing. A small initial facing adjustment is allowed only if the current center remains within 29 degrees.
* During the draw, the controller estimates motion of each joint relative to the body so that the existing movement prediction only accounts for the monster's travel once. It discards reversals, motion changes and stale poses. It projects consistent motion up to 0.36 seconds ahead, capped at 105 units and 12% of range. It recalculates as the shot approaches and favors targets within the remaining pivot time.
* A nearby leg, head or club can rule out a shot. The hunter accepts some overlap with the torso when aiming at the stomach. The estimated line of fire cannot establish the actual damage zone. Only the game resolves the hit.

## Measurement and reproduction

All three groups used freely moving High Rank Diablos in Village quest 1002, isolated solo Guild hunters, the same native Precision build and Feedback module, a level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, the same Arts and Power Coatings Lv1. Monster actions and starting HP varied. The two earlier cohorts are historical controls. The audit rechecks their original captures and all six new runs. Rates use total quest time, including travel, except for same-area hunter HP loss.

The comparison counts a step as followed by a plant when the recorded recovery decision and step belong to the same attack. Displacement is sampled over at most 0.35 seconds before planting and may include reactions. The release range forecast is compared with holding the decision-time range constant, only for shots with a changed forecast. The last aim sample from draw tick 90 onward is recorded separately from part contact. A matched stagger counter indicates a broad part group. Missing counters do not establish what was hit.

Select `guild_recorder(folder, 1002, arm="Range")` in the private Guild harness with its part observer. The [audit records](Greatbow%20range.json) contain per-shot data, metrics and hashes. Raw captures and saves stay local.

```sh
python -B tools/audit_greatbow_range.py <diablos-exit> <diablos-sight> <diablos-range> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
