# Greatbow v0.2.0 development build | Brace and replant retest

**The new controls worked in live hunts. The sample showed no improvement in overall combat performance.** All five observed late R taps in the revised five-monster set started a new plant immediately after recovery. Only two of those plants produced an arrow. Both missed. The other three ended in hit reactions.

## Using the new controls

- Tap **B** during a plant, draw or hold to resist one ordinary reaction for two seconds. The earlier window was 1.5 seconds. An unused guard still covers a roar or wind during the remaining pull. Damage still applies. Pins, major knockdowns and status effects can still interrupt.
- Brace less than a quarter second before the reaction to earn **Perfect Brace**. Keep the 10-stamina refund and one extra stagger or gust block for 0.6 seconds. The resulting ordinary shot now recovers up to eight simulation ticks sooner. Standard Guild recovery drops from 32 to 24 ticks, or 1.07 to 0.80 seconds. Faster variants keep a 12-tick minimum.
- Tap **R** again in the final 0.4 seconds of shot recovery to queue another plant. A new button press is required. The next shot uses normal planting, aim and charge rules. A recoil step, close attack, vault, interruption or sheathing cancels the request. Exhausted shots and Hunter Arts skip both new recovery benefits.

**Practical takeaway.** Queue the next plant when the monster is committed to a long recovery. When the monster passes the hunter or winds up another attack, take the opportunity to reposition. The next draw still locks your feet for about 4.8 seconds. The pivot remains limited to 35 degrees either way.

## Paired field trials

| Target | Build | Draws | Shots | Hits | Interrupted | Braces | Perfect | Replants | HP lost | HP regained | Faints |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Rathian | Original | 5 | 2 | 2 | 3 | 2 | 2 | n/a | 196 | 0 | 0 |
| Rathian | Revised | 6 | 3 | 1 | 3 | 3 | 3 | 3 | 117 | 117 | 1 |
| Glavenus | Original | 7 | 4 | 3 | 3 | 5 | 0 | n/a | 109 | 0 | 0 |
| Glavenus | Revised | 5 | 0 | 0 | 5 | 0 | 0 | 0 | 7 | 0 | 1 |
| Diablos | Original | 2 | 1 | 1 | 1 | 1 | 0 | n/a | 39 | 0 | 1 |
| Diablos | Revised | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| Rajang | Original | 2 | 1 | 0 | 1 | 0 | 0 | n/a | 0 | 0 | 1 |
| Rajang | Revised | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 1 |
| Valstrax | Original | 4 | 2 | 1 | 1 | 3 | 2 | n/a | 86 | 0 | 0 |
| Valstrax | Revised | 4 | 3 | 1 | 1 | 3 | 1 | 2 | 60 | 0 | 1 |

These are ten scripted solo openings of 90 seconds each. The same Guild test hunter used a Lv 3 Petrified Greatbow, 84 attack, 80% affinity, Lv 6 Neset gunner armor, 100 starting HP and no coating in both builds. Quests were High Rank Village 807, 910, 1002, 1006 and 1020. Each used an isolated save and a freely moving monster. Original refers to the previous v0.2.0 progression build. Both versions used the same decision rules, with attack timing based on monster motions and an R tap late in eligible recoveries. Actual inputs varied with the encounter. The earlier [competitive audit](Greatbow%20competitive%20audit.md) used different tactics.

- The original build landed 7 of 10 shots from 20 starts, with two faints. The revised build landed 2 of 6 shots from 17 starts, with five faints. A draw that remained unresolved at cutoff is included in starts. The revised hunter never got planted against Diablos and failed to fire against Rajang and Glavenus. Zeroes stay in the comparison.
- On Rathian and Valstrax, the revised build fired three shots apiece. Four of those six shots earned the shorter recovery. For the first two Rathian shots, the recorder saw a replant 0.81 seconds after each release. The hunter's boots stayed fixed through all six releases. The largest lower-tip error was 0.00049 cm.
- HP loss counts every observed decrease, including other creatures and environmental damage. Rathian recovered all 117 HP she lost against the revised hunter. Monsters lost 430 HP overall against the original build and 184 against the revision before healing, leaving 67 net against the revision. One run per build per monster cannot establish a damage trend or a clear-time ranking. A matched opponent and loadout do not guarantee the same HP roll, positioning or attack sequence.

## Separate charge trials

After the two difficult desert openings, both builds repeated Rajang and Diablos with the approach threshold increased from 14.5 to 24.5 metres. The test hunter also tried to brace earlier against the charge. The following four observations were selected for diagnosis and stay separate from the main comparison.

| Target | Build | Draws | Shots | Hits | Interrupted | Braces | Perfect | Replants | HP lost | HP regained | Faints |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Diablos | Original | 4 | 0 | 0 | 4 | 1 | 0 | n/a | 1 | 0 | 1 |
| Diablos | Revised | 3 | 0 | 0 | 3 | 1 | 0 | 0 | 3 | 0 | 1 |
| Rajang | Original | 2 | 1 | 1 | 1 | 1 | 0 | n/a | 69 | 0 | 1 |
| Rajang | Revised | 3 | 0 | 0 | 2 | 1 | 0 | 0 | 5 | 0 | 0 |

The earlier plant gave the revised hunter three attempts on each target. Five draws ended in reactions and one remained unresolved. Neither hunter fired against Diablos. In the revised run an active Brace correctly allowed a major knockdown to interrupt the draw. Neither version resisted an impact in these four trials. The extended guard duration is verified by the native timing tests. These charge trials do not show a benefit from the extra half-second.

## Stamina and damage

Brace costs 20 stamina once per plant. A Perfect Brace can restore 10 and a successful non-exhausted launch can restore another 10. With repeated plants, the lowest sampled stamina during a live draw reached 13.2 of 600 internal units on Rathian and 3.2 on Valstrax. That leaves very little reserve. The hunter still fired the follow-up in both cases. Keep the cost under review with selective replants. Damage, critical chance, status buildup, timings for the draw itself and the pivot stayed unchanged.

## Verification

The native suite passed 99 checks across two relocation addresses, including the extended guard boundary, two consecutive blocked reactions, the 12-tick R window, the native 16:5 aiming transition, cancellation, early presses and missing arrows. The Windows feedback fixture, offline projectile checks and 107,892 power checks passed. This pass covered live solo play and offline multiplayer fixtures. It did not repeat the four-player network test or measure full quest clears.

The first development build dropped a buffered R during the 16:5 transition. Its diagnostic Rathian run is excluded. The corrected version preserved that request in both the native fixture and the revised Rathian run. The revised feedback module recognizes the new combat image by size and SHA-256 and retains both earlier builds. No regular hunter save or public release was updated.

[Measurements for all 14 trials](Greatbow%20brace%20retest.json) · [Offline reader](../tools/audit_greatbow_brace.py)
