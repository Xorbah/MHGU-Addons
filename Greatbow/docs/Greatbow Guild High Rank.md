# Guild Greatbow in High Rank

**Keep the damage revision experimental.** The revised Greatbow led this set against Rathian at 34.6 net HP/min. Against Rajang it fell to 12.3, below both the original Greatbow and Great Sword. All 36 main hunts ended in three faints. These results measure the test hunters' performance under pressure. They provide no successful clear times and cannot establish weapon parity.

## What changed

The comparison used six setups per monster, each repeated three times. Both Greatbow damage profiles ran the new timing and low-health policy. A third Greatbow group used the revised damage values with the previous controller. This separates the damage comparison from the combined controller change. The trials did not isolate timing and low-health behavior from each other.

* **Precision improved.** On the same revised build the new controller earned 19 precision shots in 29 ordinary releases (65.5%). The previous controller earned zero in 22. Both used the same 24-tick plant and 120-tick pull, planted pivot and movement lock. Recorded poses on the revised build with the new controller showed zero boot drift and at most 0.00098 cm of tip drift. Wall-clock draw duration varied with load.
* **Critical-health exposure fell.** The revised hunter spent 14.3% of shared-area time below 35 HP, down from 19.2%. It initiated one plant below that threshold instead of nine. Median time to the third faint rose from 7m 02s to 8m 15s. Two of five prioritized low-health openings reached release. These observations support caution about starting a long draw during an attack recovery.
* **Precision did not guarantee hits.** The new controller connected on 12 of 30 logged shots versus 13 of 24 with the previous controller. Only two of eight connected against Rajang. On Rathian, trial B earned nine precision releases and five hits. In trial C the monster recovered all 170 HP lost.
* **Recovery changed the ordering.** Against both monsters combined, the revised Greatbow with the new controller removed 1,224 gross HP and the monsters recovered 170. With the previous controller those totals were 1,727 and 1,032. The net rate rose from 17.4 to 22.5 HP/min while the gross rate fell from 43.2 to 26.1. Across the two damage profiles using the new controller, the revised build fired 30 shots versus 14 for the original. The observed difference cannot be attributed to a damage multiplier alone.

**Next test**

Review Rajang's attack recoveries and the hunter's aim at release. Compare shots released after a stopped attack with ones started during an approach. Keep damage fixed and check the result in player-controlled hunts before changing the default.

## Complete hunts

Each row covers three attempts per monster. Rates divide total HP by total elapsed minutes, including camp, travel, healing and faint recovery. Gross counts all observed monster HP losses, including incidental damage. Net subtracts recovery. The same-area column counts only intervals that started with the hunter alive in the same hunting area as the target. Individual hunts had independent HP rolls and monster behavior.

| Guild setup | Rathian net/min | Rajang net/min | Overall net/min | Gross/min | Same-area net/min | Clears | Faints | Median duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Great Sword | 27.4 | 33.8 | 31.1 | 43.8 | 56.2 | 0/6 | 18 | 7:45 |
| Revised Greatbow | 34.6 | 12.3 | 22.5 | 26.1 | 50.5 | 0/6 | 18 | 8:15 |
| Original Greatbow | 17.6 | 19.1 | 18.3 | 18.3 | 42.9 | 0/6 | 18 | 6:13 |
| Revised Greatbow, previous controller | 15.2 | 19.1 | 17.4 | 43.2 | 37.6 | 0/6 | 18 | 7:02 |
| Heavy Bowgun | 10.2 | 10.6 | 10.4 | 21.1 | 22.7 | 0/6 | 18 | 6:32 |
| Bow | 14.0 | 6.9 | 9.9 | 10.5 | 24.0 | 0/6 | 18 | 7:14 |

## Timing and accuracy

**Counting correction.** A point-blank impact can appear between a fire request and the confirmed launch one frame later. Matching the new shell to the confirmed action adds one Rathian hit each to the revised and original Greatbow groups, plus one to the original calibration trial. The HP readings, release timing and outcomes are unchanged.

The [timing controller](../tools/greatbow_cue.py) starts a normal R hold, then renews it in shorter intervals as the pull approaches full draw. The hunter stops renewing the hold before full tension. A release gets the precision bonus during the first seven ready ticks. The controller cannot extend that window. Art activation, strain and the previous hit can confound motion values. The audit reads the current committed release, checks the Art counters and filters late holds. Precision counts use sampled ordinary recoveries. A release recorded in the precision window can still miss. Shot contacts use the native launch log and target actor, including Arts.

| Greatbow setup | Monster | Plants | Interrupted | Precision / sampled ordinary | Shots hitting / fired | Unsampled recoveries |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Revised Greatbow | Rathian | 29 | 6 | 14/21 | 10/22 | 0 |
| Revised Greatbow | Rajang | 16 | 8 | 5/8 | 2/8 | 0 |
| Revised Greatbow | Both | 45 | 14 | 19/29 | 12/30 | 0 |
| Original Greatbow | Rathian | 15 | 7 | 6/8 | 3/8 | 0 |
| Original Greatbow | Rajang | 14 | 8 | 6/6 | 3/6 | 0 |
| Original Greatbow | Both | 29 | 15 | 12/14 | 6/14 | 0 |
| Revised Greatbow, previous controller | Rathian | 22 | 6 | 0/14 | 10/16 | 0 |
| Revised Greatbow, previous controller | Rajang | 17 | 9 | 0/8 | 3/8 | 0 |
| Revised Greatbow, previous controller | Both | 39 | 15 | 0/22 | 13/24 | 0 |

## Low-health decisions

The [test hunter](../tools/greatbow_precision.py) can prioritize one attack at 1 to 84 HP when a qualifying opening appears. It checks for a loaded coating, sufficient stamina, distance, elevation, a new opening and no pending drink. Outside a confirmed knockdown, it requires a stationary target recovering from an attack. Below 35 HP it prefers an available heal during those recoveries. A retry delay or exhausted supply can permit a shot. The old controller could attack below 35 HP on a stationary target without this check.

| Greatbow setup | Prioritized decisions | Planted / fired from those decisions | All plants below 35 HP | Released from those plants | Time below 35 HP in shared area | Confirmed drinks after meeting |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Revised Greatbow | 5 | 5 / 2 | 1 | 0 | 14.3% | 16 |
| Original Greatbow | 2 | 2 / 0 | 0 | 0 | 15.3% | 14 |
| Revised Greatbow, previous controller | n/a | n/a | 9 | 6 | 19.2% | 24 |

The low-health table links a decision to a plant within 1.2 seconds and looks for the matching recovery on that same draw. A release alone does not establish that the shot hit. The last two columns use the entire sample for each setup, including hunts where no priority decision occurred. A confirmed drink requires the item action and at least 20 HP restored after the first encounter.

## Individual records

| Monster | Setup | Trial | HP at start | HP at end | Gross loss | Recovery | Net loss | Duration | Faints |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rathian | Revised Greatbow | A | 4365 | 3984 | 381 | 0 | 381 | 10:59 | 3 |
| Rathian | Revised Greatbow | B | 4500 | 4141 | 359 | 0 | 359 | 4:26 | 3 |
| Rathian | Revised Greatbow | C | 4365 | 4365 | 170 | 170 | 0 | 5:57 | 3 |
| Rathian | Original Greatbow | A | 4365 | 4213 | 152 | 0 | 152 | 6:56 | 3 |
| Rathian | Original Greatbow | B | 4230 | 4023 | 207 | 0 | 207 | 5:07 | 3 |
| Rathian | Original Greatbow | C | 4500 | 4500 | 1 | 1 | 0 | 8:19 | 3 |
| Rathian | Revised Greatbow, previous controller | A | 4365 | 4107 | 716 | 458 | 258 | 7:46 | 3 |
| Rathian | Revised Greatbow, previous controller | B | 4230 | 4230 | 172 | 172 | 0 | 4:27 | 3 |
| Rathian | Revised Greatbow, previous controller | C | 4500 | 4496 | 406 | 402 | 4 | 5:02 | 3 |
| Rathian | Bow | A | 4500 | 4430 | 70 | 0 | 70 | 7:11 | 3 |
| Rathian | Bow | B | 4365 | 4226 | 139 | 0 | 139 | 4:31 | 3 |
| Rathian | Bow | C | 4365 | 4332 | 60 | 27 | 33 | 5:34 | 3 |
| Rathian | Heavy Bowgun | A | 4365 | 4354 | 81 | 70 | 11 | 6:21 | 3 |
| Rathian | Heavy Bowgun | B | 4365 | 4165 | 395 | 195 | 200 | 6:42 | 3 |
| Rathian | Heavy Bowgun | C | 4500 | 4500 | 139 | 139 | 0 | 7:41 | 3 |
| Rathian | Great Sword | A | 4365 | 4075 | 373 | 83 | 290 | 7:05 | 3 |
| Rathian | Great Sword | B | 4500 | 4419 | 431 | 350 | 81 | 7:06 | 3 |
| Rathian | Great Sword | C | 4230 | 4036 | 383 | 189 | 194 | 6:29 | 3 |
| Rajang | Revised Greatbow | A | 5580 | 5439 | 141 | 0 | 141 | 8:29 | 3 |
| Rajang | Revised Greatbow | B | 5445 | 5429 | 16 | 0 | 16 | 8:57 | 3 |
| Rajang | Revised Greatbow | C | 5580 | 5423 | 157 | 0 | 157 | 8:01 | 3 |
| Rajang | Original Greatbow | A | 5580 | 5442 | 138 | 0 | 138 | 7:34 | 3 |
| Rajang | Original Greatbow | B | 5445 | 5300 | 145 | 0 | 145 | 5:31 | 3 |
| Rajang | Original Greatbow | C | 5580 | 5512 | 68 | 0 | 68 | 5:20 | 3 |
| Rajang | Revised Greatbow, previous controller | A | 5445 | 5445 | 0 | 0 | 0 | 8:38 | 3 |
| Rajang | Revised Greatbow, previous controller | B | 5445 | 5163 | 282 | 0 | 282 | 7:04 | 3 |
| Rajang | Revised Greatbow, previous controller | C | 5310 | 5159 | 151 | 0 | 151 | 7:00 | 3 |
| Rajang | Bow | A | 5310 | 5193 | 117 | 0 | 117 | 8:16 | 3 |
| Rajang | Bow | B | 5580 | 5533 | 47 | 0 | 47 | 8:30 | 3 |
| Rajang | Bow | C | 5580 | 5578 | 2 | 0 | 2 | 7:16 | 3 |
| Rajang | Heavy Bowgun | A | 5445 | 5369 | 76 | 0 | 76 | 4:39 | 3 |
| Rajang | Heavy Bowgun | B | 5580 | 5512 | 68 | 0 | 68 | 6:55 | 3 |
| Rajang | Heavy Bowgun | C | 5445 | 5407 | 38 | 0 | 38 | 5:32 | 3 |
| Rajang | Great Sword | A | 5445 | 5138 | 307 | 0 | 307 | 9:20 | 3 |
| Rajang | Great Sword | B | 5310 | 4861 | 449 | 0 | 449 | 10:39 | 3 |
| Rajang | Great Sword | C | 5310 | 5106 | 204 | 0 | 204 | 8:23 | 3 |

## Test conditions and calibration

These were automated solo runs on Village 807 (Rathian) and 1006 (Rajang). Each run used a fresh isolated test save. The hunter left camp after an Ancient Potion raised health to 150 and stamina to 900 internal units. Rajang hunters also used a Cool Drink. All used level 4 Rathalos S armor appropriate to their weapon class. Each hunter carried ten Mega Potions. Hunter Arts started with empty meters. Greatbow equipped Siegebreaker III and Dragonstake III. Comparison classes equipped the same two defensive Arts as one another.

Greatbow used its level 3 starter weapon with 99 attack, 80% affinity and 50 Power Coatings Lv1. Bow and Heavy Bowgun used level 7 starter weapons with 195 attack and 50 Power Coatings Lv2 or 99 Normal Lv2 rounds respectively. Great Sword had 185 attack at level 7. Neither Greatbow build enabled Draw Guard. The test profiles used 180/185 and 165/175 motion values for standard/precision shots respectively. Guild overdraw remained 190.

Four fixed-duration trials preceded the progress-based comparison. These calibration attempts used a 295-frame R hold and showed substantial variation in ready ticks under load. They are listed here separately and excluded from the 36 main hunts. The two recorder versions differ in how they select the controller and send overlapping R inputs to the two progress-based Greatbow groups. The audit checks the expected native build and input policy for each group. Up to four audit instances shared a PC with varying background load.

| Calibration | Monster | Precision / ordinary | Net HP | Faints |
| --- | --- | ---: | ---: | ---: |
| Revised Greatbow | Rathian | 1/3 | 0 | 3 |
| Revised Greatbow | Rajang | 0/2 | 89 | 3 |
| Original Greatbow | Rathian | 0/6 | 319 | 3 |
| Original Greatbow | Rajang | 0/1 | 76 | 3 |

No other attempts were excluded.

The [audit script](../tools/audit_greatbow_precision.py) verifies the launcher build, live equipment, preparation, free monster behavior, native outcome, trial identity and controller hashes. Run `python -B tools/audit_greatbow_precision.py "$trial" "$output"` on the private recording folder to recreate the [anonymized results](Greatbow%20Guild%20High%20Rank.json). The raw traces, screenshots, logs and test saves remain local.
