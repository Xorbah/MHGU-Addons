# High Rank Greatbow targeting

**Use the new controller for Rajang. Keep the previous controller for Rathian and Diablos.** The [Guild test hunter](../tools/greatbow_guild.py) selects those policies by quest. These changes affect the automated hunter only. Players retain manual aiming and the same planted pivot, damage and draw timing.

The first 18 solo hunts compared the previous controller with the new aiming and shot selection together. The six additional hunts kept the earlier shot choices and changed only the aiming method. They were run after the main comparison and are shown separately. Every row covers three fresh attempts. All 24 ended in three faints, so this test gives no clear times.

## Recorded performance

| Monster | Controller | Hits / shots | Accuracy | Hits/min | Gross HP/min | Net HP/min | Plants interrupted / started |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rajang | Previous | 2/6 | 33.3% | 0.104 | 15.5 | 15.5 | 8/14 |
| Rajang | New aim and selection | 6/8 | 75.0% | 0.326 | 38.0 | 38.0 | 12/20 |
| Rathian | Previous | 11/15 | 73.3% | 0.574 | 54.7 | 39.6 | 5/21 |
| Rathian | New aim and selection | 2/5 | 40.0% | 0.107 | 13.2 | 4.2 | 8/13 |
| Rathian | New aim only | 9/14 | 64.3% | 0.421 | 52.2 | 38.4 | 12/26 |
| Diablos | Previous | 8/11 | 72.7% | 0.356 | 24.7 | 24.7 | 3/14 |
| Diablos | New aim and selection | 6/13 | 46.2% | 0.257 | 18.0 | 18.0 | 1/14 |
| Diablos | New aim only | 2/6 | 33.3% | 0.101 | 8.1 | 8.1 | 4/10 |

Per-minute rates pool full elapsed time, including camp, travel, healing and faints. A hit is a confirmed launch with one or more contacts on the quest target, including Hunter Arts. Gross damage includes all observed HP losses, including incidental damage. Net damage subtracts monster healing. Interruption counts use observed reactions and can leave unresolved plants.

* **Rajang.** The new hunter landed two of two, four of five and zero of one. It fired more often, but 12 of its 20 draws were interrupted. The first two attempts account for all the improvement. The small sample cannot separate the effect of leading from the change in opening selection.
* **Rathian.** The combined changes cut shots from 15 to five. Restoring the original attack selection brought shots back to 14. The earlier controller still landed more shots per minute. Results varied widely. One of its hunts accounted for 647 of the 758 net HP removed.
* **Diablos.** The new controller released 13 shots in 14 plants but hit only six. The earlier controller connected eight times in 11 shots. The follow-up with only the new aim was also weaker.

Across the three monsters, applying both changes everywhere reduced hits from 21/32 to 14/26 and net HP/min from 26.4 to 19.8. The per-monster choice is based on those observations. There is no independent pooled estimate for the selected mix.

## How the test hunter aims

The [new policy](../tools/greatbow_target.py) estimates motion from two consecutive segments, rejects abrupt changes and limits how far it leads. It updates the forecast during the draw, allowing for the remaining pull and estimated flight time. It stops steering toward targets directly behind the hunter. The controller sends ordinary stick inputs and leaves the planted pivot limits in place.

The hunter checks attack recovery, movement, range, elevation and stamina before planting. It looks for the end of a rush or leap and avoids aiming through a burrow. Existing progress-based R holds still control release. The [aiming-only follow-up](../tools/greatbow_aim_only.py) uses the earlier plant and item decisions.

## Verification

Both groups and the follow-up used the same experimental precision image, level 3 Petrified Greatbow, 99 attack, 80% affinity, 50 Power Coatings Lv1 and level 4 Rathalos S gunner armor. All used Guild style, the same Arts and camp preparation, disposable saves and freely moving monsters on quests 1006, 807 and 1002. The standard and precision motion values stayed at 180 and 185. The 24-tick plant and 120-tick pull still take 4.8 seconds at normal speed. No passive Draw Guard was enabled.

Across 78 recorded release poses, maximum measured boot drift was zero and maximum tip drift was 0.00109 cm. The sample does not cover every frame. Up to four audit clients shared a PC with variable load. Monster behavior and starting HP were independent. One additional Rathian attempt with the new controller was retained separately and repeated after 116.3 seconds of stalled pursuit outside the monster's area, above the established 90-second limit.

The [audit](../tools/audit_greatbow_target.py) checks equipment, preparation, build and controller hashes, movement restrictions, release counts, contact totals and outcomes. An impact from a new shell can be logged before the launch is confirmed. An age-zero contact between the fire request and its confirmation on the same or following frame is counted with that shot. The [previous High Rank report](Greatbow%20Guild%20High%20Rank.md) was corrected with the same rule.

Run `python -B tools/audit_greatbow_target.py "$main" "$output" --followup "$aim_only"` from the Greatbow folder with the private trial directories to reproduce the [anonymized results](Greatbow%20targeting.json).

## Individual attempts

| Monster | Controller | Trial | Starting HP | Ending HP | Hits / shots | Precision / ordinary | Time to third faint |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Rathian | New aim only | A | 4365 | 4195 | 2/3 | 1/3 | 7:48 |
| Rathian | New aim only | B | 4365 | 4312 | 1/2 | 0/2 | 5:22 |
| Rathian | New aim only | C | 4230 | 3632 | 6/9 | 2/7 | 8:14 |
| Rathian | Previous | A | 4500 | 3853 | 5/8 | 7/7 | 7:24 |
| Rathian | Previous | B | 4365 | 4254 | 3/4 | 0/4 | 6:00 |
| Rathian | Previous | C | 4500 | 4500 | 3/3 | 0/3 | 5:45 |
| Rathian | New aim and selection | B | 4230 | 4225 | 0/1 | 0/1 | 4:31 |
| Rathian | New aim and selection | C | 4500 | 4426 | 1/1 | 0/1 | 5:29 |
| Rathian | New aim and selection | D | 4500 | 4500 | 1/3 | 0/3 | 8:38 |
| Diablos | New aim only | A | 5445 | 5333 | 1/4 | 2/4 | 6:29 |
| Diablos | New aim only | B | 5580 | 5534 | 1/2 | 0/2 | 7:56 |
| Diablos | New aim only | C | 5580 | 5577 | 0/0 | 0/0 | 5:27 |
| Diablos | Previous | A | 5445 | 5370 | 1/1 | 1/1 | 8:29 |
| Diablos | Previous | B | 5445 | 5267 | 3/5 | 2/5 | 7:08 |
| Diablos | Previous | C | 5445 | 5144 | 4/5 | 0/4 | 6:51 |
| Diablos | New aim and selection | A | 5445 | 5301 | 2/4 | 4/4 | 6:12 |
| Diablos | New aim and selection | B | 5445 | 5345 | 2/5 | 5/5 | 8:37 |
| Diablos | New aim and selection | C | 5445 | 5269 | 2/4 | 1/4 | 8:32 |
| Rajang | Previous | A | 5310 | 5298 | 0/1 | 1/1 | 8:05 |
| Rajang | Previous | B | 5310 | 5310 | 0/2 | 1/2 | 5:12 |
| Rajang | Previous | C | 5580 | 5294 | 2/3 | 2/3 | 5:59 |
| Rajang | New aim and selection | A | 5580 | 5341 | 2/2 | 1/2 | 5:40 |
| Rajang | New aim and selection | B | 5580 | 5119 | 4/5 | 4/5 | 7:22 |
| Rajang | New aim and selection | C | 5445 | 5445 | 0/1 | 1/1 | 5:23 |
