# Guild Greatbow defense and precision retest

**Keep the default build unchanged.** Revised damage earned a larger trial. The extra guard worked in live combat, but the share of draws that reached release stayed close to 70% with or without it.

## What the trials isolate

The prior High Rank audit recorded 33 interruptions in 79 draws. Rechecking the final sampled phase and next reaction gave 11 ordinary pull reactions, eight other pull reactions, seven reactions during planting or holding, and seven faints. Only the first group contained candidates for the new passive protection. Available Brace protection and the number of previous hits also matter.

* **Guard** can resist one ordinary impact or gust during the Guild string pull. The game still applies HP damage. Regular Brace and Perfect Brace take priority. A successful Perfect Brace prevents a later passive block on that draw. This trial excludes planting, full hold, Hunter Arts, heavy reactions, roars, pins and lethal hits. The passive guard has no separate stamina cost.
* **Revised damage** raises ordinary motion value from 165 to 180 and precision from 175 to 185. The earlier 195 trial remains available separately. Guild overdraw and the Seregios precision perk retain their 190 values. The new 185 precision value passed the native tests. None of the 23 live releases in this profile showed 185. Eighteen showed 180, two showed 190 and three were exhausted at 132.
* Both profiles keep the 24-tick plant, 120-tick pull, position lock, existing pivot, projectile speed, recovery, stamina costs, affinity and status rates. The two experiments were run separately. Neither is enabled by default.

## Low Rank Great Maccao

Each run used a fresh isolated save, a level 2 Petrified Greatbow, 76 attack, 80% affinity, level 3 armor and 50 Power Coatings Lv1. All scripted launches sampled the intended coating. The same Guild controller started Village quest 206 in area 5 with 100 HP against a freely moving monster. Up to four clients ran concurrently. Net HP/min uses total health removed divided by total wall time, including travel and carts.

| Profile | Clears | Faints | Releases / starts | Interrupted | Target contacts | Net HP/min |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 0/2 | 6 | 31/44 (70.5%) | 13 | 11 | 44.0 |
| Guard | 0/2 | 6 | 26/37 (70.3%) | 11 | 11 | 48.7 |
| Revised damage | 1/2 | 4 | 23/38 (60.5%) | 15 | 17 | 72.0 |

| Profile | Run A | Run B |
| --- | --- | --- |
| Control | 860 → 312 HP, three faints | 860 → 479 HP, three faints |
| Guard | 800 → 255 HP, three faints | 920 → 311 HP, three faints |
| Revised damage | 800 → 0 HP, 8m 53s, one faint | 800 → 42 HP, three faints |

The guard activated seven times. Four guarded draws reached release. On the first, the hunter fell from 77 to 65 HP and kept drawing. Three other guarded draws still broke before release. Overall interruptions during ordinary pull reactions fell from seven to two, but planting, holding and stronger reactions still ended draws.

The damage profile had 17 target contacts against 11 for control. Both damage hunts also drew the 800 HP monster. The 9.1% increase in ordinary motion value explains only part of the gap in net HP/min. These two attempts per profile cannot establish weapon parity or a stable clear rate.

The game recorded 77 completed-shot poses. Boot drift was zero at the reported precision and maximum tip error was below 0.001 cm. During one interrupted damage draw, the sampled hunter position shifted up to 35 cm on one axis at the hit. The next sample showed knockback 47 ms later. The planted anchor stayed fixed. The raw sample is retained.

## Separate direct checks

I chose inputs from live game frames through the test controller with scripted combat and automatic steering disabled. These short, unpaused checks ended after the first faint. The first input in the initial run was late, 57 seconds into the encounter. The second began at the opening. Together they recorded 11 starts, six releases, five passive guards and three releases following a passive guard. All six shots missed. These uncoated checks demonstrate how the guard behaves under successive hits. They provide no damage comparison or human-player benchmark.

## Verification and next decision

The control matches the previous native image byte for byte. The guard fixture tests both ends of the pull, all six styles, one use per draw, lethal hits and bypass reactions at two relocation addresses. Both feedback fixtures, six host profiles, 97 Python tests and 107,892 power checks passed. Build with the existing native inputs and `--greatbow-balance guard` or `--greatbow-balance precision`. Use the opt-in `GB_GUILD_TRIALS=1` feedback build only with matching lab images. The original damage, recovery and velocity trials remain available.

Run `python -B tools/audit_greatbow_guard.py "$trial" "$results"` against the local captures and native validation reports to reproduce the [anonymized results](Greatbow%20Guild%20defense.json). The two direct encounters are separate from the six scripted hunts.

Next, repeat control and revised damage with matched monster HP and more comparable attack openings. Record precision releases deliberately and compare actual contacts at equal hit zones. Keep guard experimental while testing how often a second hit interrupts a protected pull. Avoid combining the changes until their individual effects are clearer.
