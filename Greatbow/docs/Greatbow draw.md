# Greatbow draw trial against High Rank Diablos

**The 3.6-second draw improved overall firing frequency and damage, but the test hunter still failed every hunt.** Keep this timing for a second trial with the release input calibrated to the shorter pull. Damage and recovery stayed at the previous Power settings.

## Six live hunts per build

The comparison uses six new solo Guild hunts against freely moving Diablos and the previous six [Escape hunts](Greatbow%20escape.md). Both groups used the same recorder and controller, quest 1002, isolated test hunters, gear, style, Hunter Arts and Power Coating. No hunts were excluded. Monster behavior and starting HP varied between runs.

| Measure | 4.8 seconds | 3.6 seconds |
| --- | ---: | ---: |
| Median observed plant to full draw | 4.812 s | 3.625 s |
| Median observed plant to launch | 4.922 s | 3.852 s |
| Plants / launches / hits on Diablos | 26 / 23 / 14 | 32 / 30 / 23 |
| Interrupted draws | 3 | 2 |
| Hit rate | 60.9% | 76.7% |
| Shots per quest minute | 0.541 | 0.655 |
| Shots per same-area minute | 1.290 | 1.605 |
| Direct damage | 1,056 | 1,390 |
| Direct damage per quest minute | 24.8 | 30.3 |
| Direct damage per same-area minute | 59.25 | 74.37 |
| Median individual hunt damage per quest minute | 20.2 | 20.7 |
| Mean damage per hit | 75.4 | 60.4 |
| Precision releases / ordinary shots | 22 / 22 | 19 / 29 |
| Hunter HP lost per same-area minute | 176.7 | 165.0 |
| Mean HP lost within two seconds of launch | 8.41 | 7.45 |
| Clears | 0 / 6 | 0 / 6 |

Quest minutes include travel and returns from camp. Same-area minutes count time spent in the same area as Diablos. Direct damage includes verified Hunter Art contacts. Each group fired one Siegebreaker. Four points of net HP loss in each group could not be linked to shots and are excluded from direct damage. One post-shot window per group was incomplete. Both groups ended every quest on the third faint, so there is no clear-time comparison.

## How consistent was the improvement?

| New hunt | Quest seconds | Shots | Hits | Direct damage | Damage per quest minute |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 418 | 2 | 2 | 90 | 12.9 |
| B | 476 | 5 | 3 | 137 | 17.3 |
| C | 655 | 6 | 5 | 384 | 35.2 |
| D | 391 | 4 | 4 | 156 | 24.0 |
| E | 353 | 3 | 2 | 102 | 17.3 |
| F | 456 | 10 | 7 | 521 | 68.6 |

Hunt F contributed 37.5% of the shorter build's direct damage. The best baseline hunt contributed 39.2% of its group's damage. Removing the highest-damage hunt from each group as a sensitivity check gives 18.1 versus 22.7 direct damage per quest minute. The group rate rose 22.1% with all hunts included, while the median individual rate rose only about 2%. The small sample and variation between hunts limit conclusions about balance.

The controller missed the precision bonus on ten ordinary shots. Eight already showed at least seven ready ticks in the last sample before launch. The hunter also missed four of five shots released during burrow motions. The next trial should adjust hold renewal to the shorter timeline and keep damage at the existing Power settings. Compare the same firing policy before changing which openings the hunter takes.

## Timing and verification

The optional `draw108` build keeps the 24-tick plant and shortens the ordinary pull from 120 to 84 ticks at 30 ticks per second. It traverses the same animation, passes the midpoint cue once and preserves the full-draw pose. Fast-draw families retain their 24-tick advantage. The Aerial landing follow-up keeps its separate 40-tick pull. The original Power profile and public installer are unchanged.

The native validator checked the 108-tick movement lock at both relocation addresses. All 24 fixed contact cases matched the original Power build at both addresses. All 32 sampled live pulls had zero recorded root and planted-tip drift. The feedback module was rebuilt to recognize the new native image and updated effect addresses. It retains the same pivot speed. The live observations use the recorder clock and include sampling and frame-rate variation. The nominal draw duration is determined by game ticks.

The [audit data](Greatbow%20draw.json) contains both groups, individual releases, timings and build identifiers. Use `--greatbow-balance draw108` with the Guild trial feedback build and `guild_recorder(folder, 1002, arm="Escape")`. To reproduce the comparison from the local captures, run the following commands.

```sh
python -B tools/audit_greatbow_draw.py <diablos-escape> <diablos-draw108> <diablos-power>/power/validation.json report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
