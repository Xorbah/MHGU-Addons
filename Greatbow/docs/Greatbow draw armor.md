# Greatbow final-second draw armor

The local `armor90` build protects the final second of the pull. It keeps the 3.0-second standard draw, planted movement lock, pivot, post-shot strafe, and damage values from `strafe90`. The public installer is unchanged.

## How it works

The standard draw plants for 24 ticks and pulls for 66. From tick 60 until tick 90 the hunter resists ordinary knockbacks and wind pressure (GU group 64, actions 1–5 and 17). The window ends on reaching full charge, even if the hunter continues holding. Fast-draw weapons and accelerated landing or counter pulls use their own final 30 ticks. Existing vault armor remains separate.

The armor suppresses eligible reactions, including repeated impacts. The hunter still loses HP and can faint. Major knockdowns, roars, pins and status reactions can still interrupt the hunter. A paid Brace resolves first and retains its normal stamina costs and Perfect Brace rewards. Passive armor grants no refunds.

## Live High Rank retest

Two solo Guild hunts per target used isolated saves, freely moving monsters, the same gear, supplied items, controller and recorder as the [previous six Greatbow runs](Greatbow%20field%20strafe.md). Both groups used the original field controller to keep the input policy constant. Results include failed draws and misses. All six scored retests ended on the third faint.

| Target | Previous releases / plants | With armor | Hits / releases | Passive reactions resisted | Net monster HP/min before | With armor |
|---|---:|---:|---:|---:|---:|---:|
| Rathian | 11/13 | 3/4 | 3/3 | 0 | 74.16 | 30.10 |
| Rajang | 6/8 | 11/12 | 6/11 | 1 | 48.73 | 58.23 |
| Glavenus | 6/9 | 4/7 | 4/4 | 0 | 46.52 | 18.41 |
| Combined | 23/30 | 18/23 | 13/18 | 1 | 57.41 | 36.76 |

**Rajang A, plant 7.** The hunter went from 93 to 38 HP while the armor counter advanced once. The hunter remained at the same coordinates through launch, fired 0.235 seconds later and hit Rajang. The counter measures suppressed reactions, not damage prevention. No other scored plant used passive armor.

Three of the five interrupted plants ended in a heavy knockdown, including one during the protected window against Glavenus. Two ended during planting. All five are outside the intended protection. The median observed time to ready was 3.000 seconds. The 21 pulls with multiple pose samples showed zero sampled root and tip drift. The other two attempts ended while planting.

Completion rose from 76.7% to 78.3%. Accuracy fell from 87.0% to 72.2%, with five misses against Rajang. Firing frequency fell from 0.65 to 0.47 releases per quest minute. Net HP/min includes travel, returns from camp, and monster healing. The one confirmed armor activation and the small sample cannot explain the overall change in performance. A useful next test is to compare the same attack openings with armor enabled and disabled while logging missed firing opportunities.

## Evidence and limits

The first Rathian attempt was replaced because an 8.8-second recording gap and a later gap left releases 8 and 9 without recovery poses. Its counters recorded 11 plants, nine shots and one resisted reaction. The [audit data](Greatbow%20draw%20armor.json) preserves it separately under `partial`. The six scored runs have a verified recovery record for each launch. Sampling gaps reached 15.2 seconds outside the draw and 1.3 seconds during a draw. These gaps can also affect the automated hunter's inputs. This is a mechanical check, with limited evidence for competitive balance or human play.

The native validation ran the new image at two relocation addresses. It checked each tick of the standard draw across all six styles, both fast families and the Aerial landing pull. It also checked repeated reactions, exclusions, HP, stamina, the movement lock and lateral recovery. All 24 native damage fixtures matched the prior build. The paired Greatbow Feedback module passed its Windows test. Multiplayer and other styles were not tested in live hunts in this pass.

## Reproduction

Build with `--greatbow-balance armor90` and use the matching `GB_GUILD_TRIALS=1` feedback module in the isolated harness. Use the archived field recorder and camp routing. The following commands use the private captures, native validation report, and archived comparison from the Greatbow folder.

```sh
python -B tools/audit_greatbow_armor90.py <armor90-folder> "docs/Greatbow field strafe.json" report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
