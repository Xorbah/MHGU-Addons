# Greatbow moves in live hunts

These are short scripted combat trials in MHGURecomp with Guild Faultbreaker. The test hunter used a separate save and the monsters moved freely after being summoned at set distances. The test setup can restore health. Use these results to check inputs, single hits and movement, not to judge survivability or overall weapon balance.

## Melee hits against Nargacuga

| Move | Confirmed damage in the test | What to look for |
|---|---:|---|
| Bow Bash | 6 and 7 | A neutral swing registered a blunt hit. The attack carried 18 KO and 12 exhaust. We did not confirm a stun. |
| Greatarrow Thrust | 14 | The moving opener registered a cutting hit with 32 motion value. |
| Ground Stake | 4 | The hit registered as the plant finished, before the arrow left the bow. |

These values come from the point and shove trials in the table below. The hit zone, affinity roll and equipment can change damage.

## Brace and recoil

The recorder counted 36 braces and 4 resisted reactions across both targets. These counts include early presses and attempts where the attack arrived after the window closed. They measure input timing in these trials. They do not estimate the probability of blocking an eligible hit. Roars and stronger knockdowns got through. A resisted reaction does not mean the hunter avoided damage.

In the evadeset run, Rathian triggered Brace twice during the plant. The first hit cost 47 HP before test recovery. Both attacks left the hunter in the stance, and both shots fired about 4.81 seconds after planting began. The recorded position and heading stayed fixed through both draws.

The hunter entered Recoil Step 5 times. A complete step back covered about 2.6 metres across 4 uninterrupted samples. B during the plant could not trigger that step. A second press after launch was required.

Across 18 completed draws the largest change in the recorded root position before release was 0.0 cm. The largest recorded change in facing was 0.00 degrees. The capture starts at plant entry and stops before the first release or interruption sample. Position samples are rounded to 0.1 cm. Forced reactions end the lock.

## Field log

Counts are for the final quest archive only. An unused brace expires after one second. Some short trials ended during combat. The runs named gust and wing used fixed input timings that missed the plant window. They are included for completeness.

| Run | Target | Bash hits | Thrust hits | Stake hits | Braces | Resisted | Steps | Shots |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| block16 | Rathian | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| block2 | Rathian | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| block30 | Rathian | 0 | 0 | 1 | 2 | 0 | 0 | 0 |
| evadeangle | Rathian | 0 | 0 | 3 | 6 | 0 | 0 | 5 |
| evadefar | Rathian | 0 | 0 | 0 | 2 | 0 | 1 | 1 |
| evadehit | Rathian | 0 | 0 | 2 | 4 | 2 | 1 | 2 |
| evadenear | Rathian | 0 | 0 | 0 | 1 | 0 | 1 | 1 |
| evadeset | Rathian | 0 | 0 | 1 | 6 | 2 | 0 | 4 |
| evadestop | Rathian | 0 | 0 | 0 | 5 | 0 | 1 | 1 |
| evadewind | Rathian | 0 | 0 | 4 | 5 | 0 | 1 | 3 |
| gust | Rathian | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| point | Nargacuga | 1 | 1 | 0 | 1 | 0 | 0 | 0 |
| shove | Nargacuga | 1 | 0 | 1 | 1 | 0 | 0 | 1 |
| wing | Rathian | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What changed during testing

On the first build, a resisted hit could turn the hunter despite a fixed position. The corrected build restores both the pose and the heading captured when planting. The native test changes the heading on purpose before a hit and checks that the original heading is restored.

## Regression checks

Both module relocation tests passed, including early evade prevention, one protected reaction, insufficient stamina, expiration, and pre-launch input. The combat suite passed 107,892 power checks across 111 ranks and six styles. The archive check compared the original Bow's motion tracks, events, hit shapes and hit records with the updated files. All were preserved.

The live sample covers Guild style only. Other styles were checked in code. The automatic Aerial vault retains priority over Recoil Step.

The combat module hash starts with `1cd8cafd4b8b5964` and the Bow quest archive hash starts with `cf00400ee90f22eb`. Detailed readings are in `work/greatbow-hunt-01/moveset/results-final.json` under the development folder.
