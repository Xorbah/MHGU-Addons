# Diablos post-shot evasion and targeting

**Keep the new controller available for testing.** The hunter lost 27% less HP per release over the following two seconds. Direct damage per hit rose, but it fired fewer shots and missed five. All six new hunts and all six earlier controls ended on the third faint. There are no clear times.

## Six solo High Rank hunts per controller

| Measure | Earlier openings hunter | Exit trial |
| --- | ---: | ---: |
| Plants / releases / hits | 23 / 22 / 19 | 24 / 19 / 14 |
| Interrupted draws | 1 | 5 |
| Releases followed by HP loss within 2 s | 9/22 (40.9%) | 5/19 (26.3%) |
| Average hunter HP lost within 2 s per release | 19.82 | 14.37 |
| Releases followed by a loss of 30 HP or more in one sample | 6/22 | 5/19 |
| Hunter HP lost per minute in the same area | 187.0 | 171.9 |
| Average immediate damage per hit | 58.7 | 68.0 |
| Immediate damage per quest minute | 26.5 | 23.8 |
| Net monster HP lost per quest minute | 26.5 | 27.6 |
| Median of individual net rates | 23.9 | 19.1 |

The exit hunter dealt 952 immediate damage. A Dragonstake burst accounted for another 150 HP, confirmed by the Art counter in hunt B. Two HP of net loss were unassigned. This one burst accounts for the apparent advantage in pooled net rate. Hunt B alone contributed 584 of 1,104 net HP. Changes in monster behavior and positioning can have a large influence in six attempts.

## Evasion and repositioning

After the arrow launches, the controller checks attack motion, range and stamina for Recoil Step. It can then roll laterally, circle away from the head or close diagonally when Diablos has passed. It stops repositioning for a fresh opening or a new plant. It uses the existing gamepad controls.

The game confirmed 10 of 11 Recoil Step requests. The unconfirmed request coincided with a charge that cost 73 HP. Seven releases had a recorded roll in the next two seconds, up from two. The new hunter moved at least 300 game units after 13 of 19 shots compared with 14 of 22. These observations cannot establish which actions prevented individual hits. The proportion followed by a large hit barely changed.

Each two-second window starts at the native release counter and includes subsequent HP decreases even when the hunter leaves the recovery animation early. All 41 windows were observed. Recovery-phase loss alone dropped from 358 to 109 HP, which overstates the benefit because a step can end that phase.

## Where the arrows went

The test hunter reads posed joint positions, checks lateral exposure and height, then aims using ordinary pivot inputs. It prefers the tail shaft, with near wing and stomach alternatives. [Diablos shot hitzones](https://mhgu.kiranico.com/monster/65836) give the shaft 60, wings 45, stomach 40 and tail tip 10. The club is never selected. Horizontal aiming cannot correct an unfavorable height.

The last late-draw sample targeted the stomach nine times and the shaft four times. Two shots used center aim and four lacked a late target sample. The wing was considered during draws but was never the last recorded selection. The faster part sampler started during the first batch. It confirmed break groups for six of 14 hits, including one wing, one torso and two feet. The remaining two were group 6. Both tail attempts with confirmed part readings hit feet. Eight hits lack reliable part attribution. A break group can include multiple hitzones, so these results do not establish a higher weak-point hit rate.

All five misses occurred during burrow-related motions. Four releases had Diablos's root more than 1,000 units below the hunter. The fifth was during entry into the burrow. The next useful test is to avoid committing when a burrow is likely and to check whether the nearer foot blocks the tail during lateral movement. Keep the same draw, damage, pivot and movement lock for that comparison.

## Reproduction and controls

The earlier [openings hunter](Greatbow%20openings.md) remains the default. Select `guild_recorder(folder, 1002, arm="Exit")` to derive the experiment from its pinned loop. The optional `part_observer` helper generates a read-only sampler for the same isolated process. It checks pending part counters at roughly four-millisecond intervals. A match requires a fresh contact, a unique changed part counter and corresponding HP loss. Raw game files, saves and recordings stay private. The [audit records](Greatbow%20exits.json) list every shot and its outcome.

Both groups used the same native precision build, Feedback module, level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, Arts and Power Coatings Lv1. The quest was Village 1002 against freely moving Diablos. The new hunts used isolated saves and no monster control. No attempts were excluded. The 24-tick plant and 120-tick draw remain 4.8 seconds at 30 Hz. Hunter root and planted tip showed zero measured displacement across 24 sampled pulls in the new group.

```sh
python -B tools/audit_greatbow_exit.py <diablos-recovery-read> <diablos-exit> report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
