# Greatbow firing opportunities against High Rank Diablos

**The revised hunter finished more of its draws and landed more hits without taking damage. It still lost every hunt, and net damage per minute fell about 20%.** These tests measure the automated hunter's decisions. They do not establish a damage deficit for the weapon.

## Live results

Each group covers six solo Guild hunts in Village quest 1002. The earlier six precision controls come from the [Diablos handling comparison](Greatbow%20Diablos.md). The pilot and corrected controller each ran six new hunts. All 18 ended in three faints. No attempts were excluded.

| Hunter | Plants | Interruptions | Released | Hits | Hits without HP loss during draw | Plants with HP loss | Net monster HP/min | Hunter HP lost/min in combat |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Earlier control | 31 | 8 | 23 | 18 | 8 | 22 | 33.1 | 194.4 |
| Initial pilot | 17 | 1 | 16 | 9 | 5 | 9 | 10.9 | 185.6 |
| Corrected | 23 | 1 | 22 | 19 | 13 | 9 | 26.5 | 187.0 |

Draw completion rose from 74.2% to 95.7%. Accuracy rose from 78.3% to 86.4%. The hunter lost HP on 39.1% of plants, down from 71.0%. A clean hit requires a logged contact with Diablos and no observed hunter HP decrease from planting through launch. The measure includes small HP losses from any source and excludes damage after firing.

The revised hunter removed 1,116 HP over 42.2 minutes, compared with 1,239 over 37.5 minutes for the earlier controller. Hits per minute in the same area slipped from 1.23 to 1.16 and same-area net damage fell from 84.6 to 68.0 HP/min. The extra hit across six hunts did not cover the longer time spent in the quest or the lower HP removed per hit. No clear times are available.

## What changed

The test hunter watches the current attack, elapsed time, recent movement and distance. It can step clear before planting, spend an opening once and follow the end of an attack into the first 0.55 seconds of a turn. A turn alone no longer qualifies. The controller resets on a lost observation or area change. It uses normal gamepad inputs for planting, aiming, Brace and release.

The pilot missed surfacing opportunities because Diablos could begin that animation underground. The corrected hunter remembers the start, waits for Diablos to emerge and settle, then checks range, height, stamina and coating. It can also take a stationary opening later in the initial encounter, after finishing coating setup.

| Corrected hunter's opening | Plants | Released | Hits | Hits without HP loss during draw |
| --- | ---: | ---: | ---: | ---: |
| Surfacing (7, 15) | 9 | 9 | 9 | 7 |
| Charge recovery (7, 4) | 3 | 3 | 3 | 2 |
| Attack (7, 8) | 5 | 4 | 2 | 1 |
| Attack (7, 21) | 1 | 1 | 1 | 0 |
| Approach or idle | 5 | 5 | 4 | 3 |

A decision is attributed to the attack that prompted it, even if the monster changes motion before the plant. Each input is matched to a new native plant within 1.2 seconds. Each hit must belong to that draw's confirmed release. All 18 post-attack inputs produced plants, 17 fired and 15 hit. The single interruption occurred after a decision during (7, 8).

## Remaining risk

The corrected hunter lost 341 HP while committed, 358 in shot recovery and 2,372 outside those phases in shared areas. The earlier totals were 1,037, 139 and 1,669. The phase is the last sampled state before each HP decrease, so it identifies when the loss occurred without assigning its cause. About 89% of the corrected hunter's losses occurred outside the planted commitment.

Next, review the hunter's exit after firing and its position before the next attack. Break down motion (7, 8) by distance and follow-up before treating it as a reliable opportunity. Retain the surfacing cue and check whether better shot placement can recover damage per hit.

## Controls and reproduction

The same precision module and Feedback binary were used throughout. The hunter carried a level 3 Petrified Greatbow, level 4 Rathalos S gunner armor, the same Arts and 50 Power Coatings Lv1 on disposable saves. Diablos moved freely. No weapon stats or animation timings changed. Planting still takes 24 ticks and pulling takes 120 at 30 Hz, for 4.8 seconds before holding. All 23 corrected pulls had repeated position samples. Maximum measured hunter root movement was zero, with up to 0.3219 game units of tip variation. Twenty-two pulls showed pivoting.

The earlier recordings informed the timing rules. These small sequential samples have different monster HP rolls, routes, attack sequences and frame pacing. The corrected hunts provide a live check of the rules, with no matched random seeds or human playtests.

The Guild field recorder selects the corrected hunter for quest 1002. Select `arm="Base"` for the previous controller or `arm="Openings"` for the revised one. Other quests retain their existing selection. The recorder verifies the controller and can derive the revised input loop from the frozen Base loop without overwriting it. Game files, raw recordings and saves remain local. The [audit data](Greatbow%20openings.json) include per-plant outcomes, health changes, motion IDs, controller hashes and per-hunt results.

```sh
python -B tools/audit_greatbow_openings.py <diablos-split> <diablos-recovery-read> report.json --pilot <diablos-openings>
python -B -m unittest discover -s tests -p 'test_*.py'
```
