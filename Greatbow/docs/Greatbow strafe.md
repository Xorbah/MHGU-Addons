# Greatbow at 3.0 seconds with a post-shot strafe

**The revised Guild Greatbow fired 54% more often and dealt 36% more confirmed direct damage per quest minute than in the previous six hunts.** Its test hunter led the four weapons in this set for net HP removed per minute. All 12 new High Rank Diablos hunts ended on the third faint. There is no clear-time comparison or demonstrated overall survival gain.

## How to play

Plant and draw for 3.0 seconds. The standard bow keeps its 24-tick plant (0.8 s) and now pulls for 66 ticks (2.2 s). Release normally. Hold the left stick left or right as the arrow leaves to move sideways relative to the firing line. Center the stick to stop. B retains Recoil Step and takes priority over the strafe. The strafe adds no invulnerability.

The hunter stays rooted through the draw. Movement requires an actual launch and a grounded firing action. The lateral window covers recovery ticks 3 through 18, beginning about 0.1 seconds after launch. Each of the 16 simulation ticks contributes up to 16 game units. Terrain, other actions and interruption can change the observed distance. The shot retains its original direction. This uses the existing follow-through pose with lateral movement. There is no new dedicated footwork animation.

The native profile keeps the previous Power damage, precision window, pivot and recovery values. Fast-draw families retain their 24-tick advantage, with a 42-tick pull. The special Aerial landing pull remains 40 ticks. These changes are in the local `strafe90` development build. The public installer is unchanged.

## Same-build comparison

Twelve new automated solo Guild hunts on Village quest 1002 used isolated camp starts, the same High Rank equipment protocol, class-specific armor, Arts and ammunition, and freely moving Diablos. No attempts were excluded. Each weapon used its own controller. All shots with sampled ammunition used the intended starting stack.

| Weapon | Hunts | Net HP removed | Net HP / quest min | Net HP / same-area min | Hunter HP lost / same-area min | Hits / shots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Greatbow | 6 | 2,522 | 64.31 | 151.73 | 164.48 | 32 / 38 |
| Hammer | 2 | 642 | 52.51 | 111.09 | 153.48 | n/a |
| Bow | 2 | 309 | 23.54 | 48.83 | 168.91 | 18 / 29 |
| Heavy Bowgun | 2 | 78 | 7.36 | 20.60 | 215.29 | 6 / 17 |

Net HP per quest minute divides total start-to-end monster HP loss by total elapsed minutes, including travel, healing and returns from camp. It includes all sources and monster recovery. Same-area rates count only intervals where the hunter was alive in Diablos's area. A release counts as a hit when at least one contact registered on Diablos.

The Heavy Bowgun hunter missed all six shots in its first run. Hammer removed 522 HP in its first hunt and 120 in its second. The variation and limited sample make a weapon tier ranking unreliable. For additional context, the [earlier High Rank field audit](Greatbow%20high%20rank%20field.md) had a median of 35.02 net HP per quest minute across 16 other Guild weapons against Diablos. Hammer and Long Sword exceeded 64.31 in those archived runs. That audit used one run per comparison weapon and a different preparation protocol. Its results are kept separate from the new comparison.

## Greatbow before and after

The baseline is the six [previous evasion hunts](Greatbow%20post-shot%20evasion.md). The new hunter uses the shorter timing for its button holds and tries to strafe away from the head or across an approaching charge. Draw speed and lateral movement changed together, so their separate contributions are unknown.

| Measure | 3.6 s with previous evasion | 3.0 s with strafe |
| --- | ---: | ---: |
| Median observed plant to ready | 3.609 s | 3.000 s |
| Median observed plant to launch | 3.703 s | 3.093 s |
| Plants / releases / hits | 33 / 29 / 25 | 41 / 38 / 32 |
| Hit rate | 86.2% | 84.2% |
| Precision / ordinary shots | 25 / 27 | 30 / 30 |
| Shots per quest minute | 0.629 | 0.969 |
| Confirmed direct damage per quest minute | 34.69 | 47.25 |
| Net HP removed per quest minute | 38.08 | 64.31 |
| Median individual net HP rate | 33.43 | 65.43 |
| Hunter HP lost per same-area minute | 159.15 | 164.48 |
| Mean HP lost within two seconds of firing | 5.39 | 5.34 |
| Heavy hits within two seconds | 3 / 28 | 4 / 38 |
| Heavy hits after launches during charge motions | 1 / 4 | 0 / 6 |
| Clears | 0 / 6 | 0 / 6 |

Direct damage requires a verified HP change linked to a shot. The new group had 1,853 confirmed direct damage and 150 separate burst damage. The remaining 519 net HP is unassigned by this conservative measure. Four multi-contact Siegebreaker releases had one or more HP changes outside the same sample as the contact counter. Their hits count, but their damage is excluded from direct totals. One earlier release had an incomplete two-second observation. A heavy hit is a sampled loss of at least 30 HP.

## Strafe and lock verification

The recorder measured the maximum displacement perpendicular to the recorded firing heading during follow-through, stopping before a roll, hit reaction or free movement. A movement of at least 40 units toward the requested side counted as confirmed. This threshold applies to measurement only.

| Direction | Commands by shot | Confirmed | Median observed displacement | Opposite direction |
| --- | ---: | ---: | ---: | ---: |
| Left | 24 | 24 | 240 units | 0 |
| Right | 14 | 13 | 224 units | 0 |

Hunt B's sixth shot went into a queued Recoil Step before lateral movement began. All six shots during charge motions had zero measured HP loss in the next two seconds. That small subset includes charge motions which may have missed regardless. Overall HP loss after firing was nearly unchanged.

All 41 sampled pulls showed zero hunter root drift. The largest initial tip adjustment was 0.09 game units in hunt E. Tip drift after the initial marker was zero. Native tests at both relocation addresses checked the 90-tick lock, both directions, a rotated shot, stick release, neutral input, interruption and a missing shell. All 24 native damage fixtures matched the 108-tick build. Live tests covered solo Guild play only. Other styles and multiplayer still need live verification on this build.

## Reproduction

Use `--greatbow-balance strafe90` with the paired Guild trial feedback build and `guild_recorder(folder, 1002, arm="Strafe90")` in the isolated harness. The [audit data](Greatbow%20strafe.json) contains the six baseline identifiers, summaries, archived rates and 12 new run records.

```sh
python -B tools/audit_greatbow_strafe90.py <diablos-evade108> <diablos-strafe90> <diablos-draw108>/draw108/validation.json "docs/Greatbow high rank field.json" report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
