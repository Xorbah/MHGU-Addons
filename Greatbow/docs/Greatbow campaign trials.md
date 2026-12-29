# Greatbow v0.2.0 campaign combat trials

**Hold off on damage changes.** All nine attempts ended in three faints. Great Maccao and Zinogre lost the most HP in the Greatbow runs. Against Valstrax only the Greatbow hunter fired. The starter weapon deserves a closer look, but one attempt per loadout and major differences in time spent in range leave its balance unresolved. There are no successful clear times to compare.

## How the hunters fared

The clock starts when the hunter enters the same area as the target. It continues through healing, faints and pursuit. Each row ends at the third faint or target defeat. A failed run has no clear time. HP lost counts all observed decreases in target HP, including any contribution from small monsters or the environment. Damage per minute uses the full elapsed time after meeting the target.

| Target | Weapon | Attack / affinity | Target HP at meeting | HP lost | HP/min | Hit releases / attempts | Hunter HP lost | Large heals | Time apart | Outcome |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Great Maccao | Greatbow | 50 / 80% | 920 | 246 | 31.3 | 5 / 16 | 790 | 9 | 2:15 | Third faint at 7:52 |
| Great Maccao | Bow | 70 / 0% | 920 | 42 | 8.0 | 6 / 12 | 526 | 4 | 2:02 | Third faint at 5:14 |
| Great Maccao | Heavy Bowgun | 80 / 0% | 920 | 19 | 3.4 | 5 / 14 | 487 | 3 | 1:58 | Third faint at 5:39 |
| Zinogre | Greatbow | 99 / 80% | 5,459 | 155 | 33.6 | 1 / 2 | 413 | 2 | 2:40 | Third faint at 4:37 |
| Zinogre | Bow | 195 / 0% | 5,777 | 99 | 19.3 | 5 / 5 | 361 | 1 | 2:54 | Third faint at 5:07 |
| Zinogre | Heavy Bowgun | 195 / 0% | 5,617 | 78 | 17.4 | 10 / 11 | 358 | 1 | 2:42 | Third faint at 4:29 |
| Valstrax | Greatbow | 140 / 80% | 10,848 | 118 | 16.4 | 2 / 2 | 385 | 2 | 4:32 | Third faint at 7:11 |
| Valstrax | Bow | 320 / 0% | 11,424 | 0 | 0.0 | 0 / 0 | 385 | 2 | 6:53 | Third faint at 8:36 |
| Valstrax | Heavy Bowgun | 320 / 0% | 10,848 | 0 | 0.0 | 0 / 0 | 533 | 5 | 3:42 | Third faint at 6:13 |

A release counts as a hit if the log records at least one projectile contact with the quest target before the next release. A Bow fan counts once. Large heals are observed gains of at least 15 HP from a positive starting value. Respawns are excluded. This is a healing proxy. The logs do not show individual critical rolls. The affinity column gives the equipped value. No status coatings or specialty rounds were used.

## What happened during the Greatbow draws

| Target | Starts | Releases | Interrupted by a reaction | Unresolved | Median plant to release | Maximum sampled horizontal drift | HP drops near contacts |
|---|---:|---:|---:|---:|---:|---:|---|
| Great Maccao | 32 | 16 | 15 | 1 | 4.81 s | 0 cm | 62, 62, 29, 36, 29 |
| Zinogre | 5 | 2 | 3 | 0 | 4.82 s | 0 cm | 134 |
| Valstrax | 3 | 2 | 1 | 0 | 4.81 s | 0 cm | 22, 82 |

The normal plant takes 0.8 seconds and the draw takes four seconds. Each completed cycle is timed from the first observed plant through release. The position check uses rounded hunter coordinates during the active draw action, excluding knockback. It cannot measure sub-centimeter movement, individual boots or the bow tip. A later log review found that the game rejected the older feedback module in all nine attempts. Pivot was unavailable. The controller chose the heading before planting. These runs cannot verify aiming while planted.

An interrupted draw requires a sampled transition to a hit reaction or faint with the planted state cleared. Unresolved draws include incomplete observations. The last column lists HP drops within 150 milliseconds of a Greatbow contact. It provides a timing cross-check. The contact counter alone cannot identify the source of every damage event.

## Why firing opportunities differed

On level ground the controller starts its ranged attacks within 955 cm for Greatbow and 735 cm for the other weapons. These are the scripted approach distances. They do not measure effective projectile range. The table counts time alive in the same area within that horizontal distance, then breaks out time in a hit reaction and time with the weapon drawn in movement or attack actions. These figures include animations where inputs may be unavailable.

| Target | Weapon | In range | Reacting to a hit | Drawn in range |
|---|---|---:|---:|---:|
| Great Maccao | Greatbow | 265.88 s | 67.71 s | 165.86 s |
| Great Maccao | Bow | 121.52 s | 43.14 s | 63.16 s |
| Great Maccao | Heavy Bowgun | 117.01 s | 37.28 s | 67.75 s |
| Zinogre | Greatbow | 42.45 s | 12.76 s | 23.06 s |
| Zinogre | Bow | 30.02 s | 8.70 s | 19.55 s |
| Zinogre | Heavy Bowgun | 35.99 s | 4.34 s | 30.31 s |
| Valstrax | Greatbow | 16.91 s | 0.20 s | 15.72 s |
| Valstrax | Bow | 1.30 s | 0.41 s | 0.00 s |
| Valstrax | Heavy Bowgun | 6.01 s | 5.40 s | 0.00 s |

Against Valstrax the Heavy Bowgun hunter spent 5.40 of its 6.01 seconds in range reacting to hits and never fired. The Bow hunter had just 1.30 seconds in range and also never fired. Greatbow landed two shots with 104 HP lost near contact out of 118 total. Neither the Heavy Bowgun damage potential nor the relative strength of the three weapons can be estimated from that matchup.

## Test conditions

- **Low Rank** — Village 2★ Vaulting Outlaw, quest 206. All three used the first Petrified weapon at Lv 1 and armor series 1 at Lv 1. All three Great Maccao started at 920 HP. At five minutes the target had lost 150 HP with Greatbow, 42 with Bow and 7 with Heavy Bowgun. The Greatbow hunter recorded nine large heals in that window. Across the whole attempt, 218 of the 246 HP lost fell within 150 ms of five Greatarrow contacts. The other 28 HP cannot be credited to those hits.
- **High Rank** — Village 9★ Whatdunnit, quest 905. Petrified Greatbow Lv 3 faced Petrified Bow and Petrified Cannon Lv 7, with armor series 447 at Lv 3. The hunters spent more than half of their measured time in a different area from Zinogre. One Greatarrow hit coincided with a 134 HP loss.
- **G Rank** — Pub G4 Hunter Dojo: Valstrax-ryu, quest 11459. Adamant Spine faced both Lv 11 Petrified weapons with armor series 1067 at Lv 6. The hunters took the quest through the Pub. All three reached Area 5 at 85 HP after the desert approach. No Cool Drinks were supplied. Heat loss after entry remains in the hunter totals. The first recovery route led to a blocked camp tunnel. All three used the same corrected exit. The Bow hunter also needed a waypoint around an obstacle in Area 2. All detours remain in the measurements.

All runs used separate local copies with staged gear, Guild Style, 100 starting HP, ten Mega Potions, no Arts, no Palicoes, no meals and no decorations. The target could move, attack and leave the area. The game chose target HP, which varied on the High Rank and G Rank quests. A controller used eight stick directions and live positions to approach, face, attack, heal and follow. Greatbow used queued draws, close-range moves and Brace. Bow used uncoated charges and Heavy Bowgun used Normal S Lv 1. No monster pinning, forced actions or HP overrides were used. Hunters started in Areas 5, 1 and 2 respectively. Concurrent clients targeted 60 FPS. Timing uses elapsed wall time, so frame pacing and the controller's ability to reach a monster both affect the results.

### Equipment validation

The pilot used armor series 446. The game kept the helmet and removed four incompatible pieces from every hunter. The pilot was discarded. All reported runs passed a check of the active weapon, armor records and occupied slots in the live game after loading. No regular save was edited.

### Next test

Repeat Great Maccao first. Let the test hunters draw at a safer distance, dodge incoming attacks, use the planted pivot, and bring appropriate ammunition and compatible coatings. Verify that every weapon can fire consistently and finish the quest before comparing repeated clear times and faint rates. Supply Cool Drinks in the desert. The remaining campaign targets and endgame fights are still untested in this comparison.

### Rechecking the results

Run `python tools/audit_greatbow_hunts.py --matched GREAT.json BOW.json HEAVY.json` for one quest with a matching `.log` next to each controller recording. The check requires recorded equipment, quest, target, stage, starting area, style, starting health and time limit. The [summary data](Greatbow%20campaign%20trials.json) contains the resulting measurements. Raw saves and logs stay outside the repository. Run `python tests/test_hunt_audit.py` for the regression tests.

The separate combat-code test passed 107,892 power checks across all 111 levels and six styles. It verifies raw power before critical hits and hit zones. It does not predict clear times.
