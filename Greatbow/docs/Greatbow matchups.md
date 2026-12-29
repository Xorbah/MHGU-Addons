# Greatbow v0.2.0 | Monster-specific attack selection

**The biggest gain was against Rathian.** The test hunter landed four of five releases across two freely moving Rathian openings, including one on approach and one on a roar. Rajang interrupted every plant. Diablos still moved out of the shot. Keep the current draw and damage while testing those matchups further.

## High Rank field comparison

Each policy faced five freely moving Village monsters twice for 90 seconds each. The comparison uses the [previous deliberate controller](Greatbow%20punish%20windows.md) on the same combat image. All ten runs on each side count, including zero releases. A hit requires native projectile contact with the quest target.

| Monster | Previous plants / releases / hits | New plants / releases / hits | Previous → new gross monster HP loss |
| --- | ---: | ---: | ---: |
| Rathian | 3 / 2 / 1 | 5 / 5 / 4 | 40 → 370 |
| Glavenus | 5 / 4 / 3 | 6 / 2 / 2 | 125 → 133 |
| Diablos | 2 / 2 / 0 | 3 / 3 / 0 | 0 → 1 |
| Rajang | 2 / 0 / 0 | 3 / 0 / 0 | 0 → 0 |
| Valstrax | 4 / 4 / 3 | 2 / 2 / 2 | 173 → 114 |
| **Total** | **16 / 12 / 7** | **19 / 12 / 8** | **338 → 618** |

The new hunter landed 66.7% of releases against 58.3% previously. It also suffered seven interrupted plants against four previously. Both sets had five openings with no hits. Faints fell from nine to seven while gross hunter HP loss rose from 1,176 to 1,240. Gross HP changes include incidental damage and count losses even if recovered later. For example, Diablos lost one HP without a Greatarrow hit. These are short scripted encounters with varying behavior and HP rolls. They do not measure full clears or establish a balance change.

## How the test hunter chooses shots

- **Rathian** gets a single opportunity on the approach or roar. The hunter skips two previously poor attack cues. It still has to survive the draw and Brace using normal inputs.
- **Diablos** must finish a known attack and turn into motion `2:3` inside 10.8 m. All three plants met this rule. By release Diablos was in `6:0` once and `7:2` twice. The turn alone is insufficient.
- **Rajang** gets more time to finish two specific chains before the hunter commits. The 11 m limit did not prevent interruption.
- **Glavenus** retains late recoveries except for one chained attack. **Valstrax** uses early recoveries or a specific turn instead of waiting for neutral after every attack. Both landed fewer hits in this small sample.
- On moving High Rank targets the test hunter estimates a short lead late in the draw, bounded to 1.45 m or 16% of range, whichever is smaller. It sends stick inputs through the usual pivot. A motion change clears the lead until fresh movement is observed. Prone targets use a direct bearing.

## Prone targets

Great Maccao gets a different approach from Rathian. The test hunter waits 1.35 seconds for the initial bounce, closes on level terrain, and aims directly at the settled target. It can take a longer uphill shot when the target is at least 65 cm above the hunter. It passes on a shot more than 45 cm downhill. The two tested flat-ground approach thresholds were 4.90 m and 2.95 m. The last 0.35 seconds of the input window allow up to 1.30 m of additional distance. These are distances before pressing R. Movement while starting the plant and monster movement can change the actual separation at release.

### Natural trips

Each set used three 120-second Village 206 encounters. One initial engagement shot per run was allowed. The knockdown count below only credits a follow-up started after a confirmed tail trip and hitting before recovery. The shot causing the trip cannot count as a follow-up.

| Controller | Trips | Plants during trip | Hits before recovery |
| --- | ---: | ---: | ---: |
| Previous | 2 | 2 | 0 |
| 4.90 m approach | 2 | 1 | 0 |
| 2.95 m approach | 2 | 2 | 2 |

Both successful follow-ups came in the same hunt. The shots made contact at 59.375 and 99.234 seconds, with at least 0.78 and 1.06 seconds left in the sampled reactions. The other two close-range hunts produced no confirmed trip. In the 4.90 m set the hunter was knocked away during the first trip and missed on the second. The small sample supports testing the closer approach further.

### Controlled knockdowns

Two 120-second runs per controller requested standard Great Maccao knockdowns without freezing the monster. The recorder counted distinct entries into the reaction. A hit only counts if recorded during the same uninterrupted down that prompted the plant.

| Controller | Knockdowns | Plants during down | Confirmed releases during same down | Hits during same down |
| --- | ---: | ---: | ---: | ---: |
| Previous | 12 | 10 | 9 | 5 |
| 4.90 m approach | 12 | 11 | 11 | 7 |
| 2.95 m approach | 12 | 10 | 9 | 7 |

One previous-controller input reached the game after recovery. The report records the resulting plant separately as expired. Sample gaps over 0.45 seconds broke continuous observation during one previous-controller reaction and one close-range reaction. The latter shot was released but has no confirmed in-window release. Neither gap earns extra down or hit credit.

The 2.95 m approach is now the test default because it matched the other new setting under controlled conditions and landed both natural follow-ups. It can leave less time to spare. Repeat with `Matchup(206, close_range=False)` for the 4.90 m comparison. Across all three free-moving encounters per setting, including opening and standing shots, the previous hunter landed 13 of 31, the 4.90 m hunter landed 17 of 28 and the 2.95 m hunter landed 14 of 27. The close setting changes only the response to a downed Great Maccao. The two new series had different attack sequences.

A separate controlled Rathian run landed five hits during five confirmed downs. One additional shot during the same trial started on a roar and is excluded from the knockdown result. The archived Rathian run landed six of six.

## Verification and reuse

The comparison includes 23 new automated live encounters and 14 archived runs. Ten new High Rank openings and six new Great Maccao trials used freely moving monsters. The other seven new runs tested triggered knockdowns separately. The hunter used isolated saves, Guild style, a Lv 3 Petrified Greatbow with 84 attack and 80% affinity, Lv 6 Neset gunner armor, 100 starting HP and no coating. No hunter save, combat code, projectile, damage table or multiplayer behavior was changed.

The 0.8-second plant and 4-second draw remained intact. New High Rank releases took a median of 4.813 seconds from plant to release, compared with 4.797 seconds previously. All 12 new High Rank releases showed zero rendered boot displacement and at most 0.00049 cm of tip deviation. The unchanged combat image has SHA-256 `624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be`.

One additional free-moving Great Maccao run lacked a rendered release marker. The reader now resets the pose reference after recovery even if the fired frame was missed. Of 105 releases with the new controller, 104 had complete pose pairs. Those showed zero boot displacement and at most 0.00055 cm of tip deviation. All hits were checked against the native target log independently of the visual marker.

The second Glavenus trial loaded the revision that added the optional Great Maccao range setting. Its only change was a constructor option and the Great Maccao distance check. The reader pins the two captured revisions. After the trials the default was set to the tested close profile.

The [matchup controller](../tools/greatbow_matchups.py) inherits the [existing test hunter](../tools/greatbow_punish.py). Feed it current target motion, location and visibility with `observe`. Use `choose` for normal movement and attack inputs, `guard` during the plant and draw, and `aim(dx, dz, yaw, tick)` for stick corrections during the draw. The ordinary in-game pivot still limits rotation. These are local testing tools. There is no targeting assist added to player controls.

[Shot timings and measurements](Greatbow%20matchups.json) · [Offline reader](../tools/audit_greatbow_matchups.py) · [Controller and reader tests](../tests/test_greatbow_matchups.py)

Rebuild with `python tools/audit_greatbow_matchups.py punish matchups --output report.json` using the two local recorder folders. The reader checks the complete trial grid, controller and combat hashes, gear, recorded cues and native target contacts. Raw captures and isolated saves stay on the test machine.
