# Diablos burrow prediction and weak-point visibility

**Keep the earlier Openings hunter as the default.** The experimental Sight hunter got more shots off, but dealt about 15% less direct damage per quest minute than the previous Exit experiment. Its only burrow warning was a false alarm. All twelve attempts ended on the third faint, so there are no clear times.

| Six solo hunts each | Exit | Sight |
| --- | ---: | ---: |
| Plants / releases / hits | 24 / 19 / 14 | 25 / 21 / 15 |
| Releases per plant | 79.2% | 84.0% |
| Hits per release | 73.7% | 71.4% |
| Releases during burrow motions or underground | 5 | 4 |
| Misses on those releases | 5 | 3 |
| Other misses | 0 | 3 |
| Immediate damage per hit | 68.0 | 63.9 |
| Immediate damage per quest minute | 23.8 | 20.3 |
| Net monster HP lost per quest minute | 27.6 | 20.3 |
| Median of individual net rates | 19.1 | 19.9 |
| Hunter HP lost per minute in the same area | 171.9 | 165.4 |
| Releases followed by HP loss within two seconds | 5/19 | 12/21 |
| Mean HP lost in those two seconds per release | 14.37 | 16.10 |

The earlier hunter dealt 952 immediate damage in 40.1 minutes, plus one 150 HP Dragonstake burst and two unassigned HP. Sight dealt 959 immediate damage in 47.3 minutes, with three unassigned HP. The median net rate moved slightly in the opposite direction from the pooled rate. This small sample gives no basis for changing the weapon's damage.

## What happened during the draw

* Four of the five earlier burrow misses followed the attack sequence used for the warning. In the new hunts, the sole warning came in hunt C and Diablos stayed above ground for the next 4.8 seconds. Two burrow misses in E followed motion `(7, 4)`. The third, in F, started from `(0, 1)`. The warning cannot explain the drop in burrow misses.
* Fifteen releases had a recorded visibility check within 0.45 seconds before the plant. Twelve favored the tail, two the stomach and one a wing. Only one of those twelve tail choices was still aimed at the tail at the last late-draw check. That arrow hit a foot group. The one confirmed tail-group hit dealt 145 damage during burrow entry in F and lacked a late aim sample.
* Across 21 releases, 15 ended with center aim. Nine had blocked candidates, five had no qualifying candidate and one exceeded the aim correction limit. The other six had one tail selection, one stomach selection and four missing late observations. Eleven of the 15 hits could be matched to part counters.
* The hunter made 19 pre-plant checks, including repeated decisions or interrupted attempts. It never triggered the optional sidestep. The 382 samples with at least one blocked candidate include repeated checks during draws. They are not 382 lost opportunities.
* An offline check used the last rounded draw pose within 0.35 seconds of each release, paired with a hunter sample within 0.1 seconds of the pose. Of 17 qualifying poses, 11 had no eligible joint, including four inside the 420-unit minimum range. Testing points 35 units to either side of the tail shaft and 50 units to either side of each wing opened no new lanes in those 11 poses. This tests the visibility estimate only.

The weapon retained its 24-tick plant, 120-tick draw (4.8 seconds combined at 30 Hz), movement lock, pivot and damage. Across 25 observed pulls, maximum measured hunter displacement was zero and maximum tip displacement was 0.0141 game units. No hunts were excluded.

**Next test** — Track which openings leave a reachable shot at release, including distance, angle and time to the next attack. Compare a change to pre-plant positioning alone against Exit. Avoid a blanket veto on another attack sequence given the false warning and the successful hit during burrow entry.

## What the test hunter changed

The optional `Sight` controller watches for Diablos moving from motion `(2, 7)` into `(7, 8)`. At least 3.4 seconds into the latter motion, it passes on an otherwise eligible late opening and moves sideways. The audit checks the next 4.8 seconds for burrow motions or a root more than 325 units below the hunter. An area change, faint or gap over 0.45 seconds ends observation without credit. A burrow seen at release and a correctly predicted burrow are separate measurements.

Before planting in a recovery opening, the hunter estimates whether the torso, head, tail club or either leg crosses the projected path to a candidate joint. It can take one short sidestep before committing. During the draw it checks again and uses the existing pivot controls. It prefers the tail shaft, then a wing or stomach, with center aim as a fallback. The collision estimates use approximate radii and a fixed flight height profile. Only the game resolves contact and damage. A matched part counter identifies a broad break group, which can cover several hitzones.

## Reproduction

The six new isolated solo runs used Guild style and Village High Rank quest 1002 against freely moving Diablos. The [six earlier Exit runs](Greatbow%20exits.md) used the same native Precision build, Feedback module, level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, Arts and Power Coatings Lv1. The groups did not share a scripted sequence of monster actions. Quest rates include travel and returns from camp. Combat HP loss uses time in the same area. Post-shot loss counts HP decreases during the two seconds after release.

Use `guild_recorder(folder, 1002, arm="Sight")` with the isolated Guild harness and part observer. The [audit records](Greatbow%20sight.json) include release histories and controller hashes. The raw captures and saves remain local.

```sh
python -B tools/audit_greatbow_sight.py <diablos-exit> <diablos-sight> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
