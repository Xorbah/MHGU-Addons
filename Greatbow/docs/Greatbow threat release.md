# Threat-based Emergency Release

The Guild test hunter now checks incoming attacks during the draw. Only the automated hunter changed. The live runs used the identical [Emergency Release build](Greatbow%20emergency%20release.md), Greatbow Feedback module, equipment, camp supplies and controls. This decision rule does not fire arrows for players.

## Decision rule

After the first 45 simulation ticks, the hunter can stop renewing R on its own active draw. The controller estimates when the current monster attack will reach the hunter using the attack animation, elapsed time, separation, recent approach speed and sideways motion. A fast direct approach can also trigger the check when the animation has no known impact time.

The projected hit must be within reach, 0.20 to 0.95 seconds away, and at least 0.08 seconds before full charge. The hunter considers a release for a heavy reaction, a hit likely to arrive before hyper armor takes effect, or a hit at low HP. It allows 0.12 seconds of uncertainty around the start of armor. Low HP means 60 or less for Rathian, 75 for Rajang and 65 for Glavenus, based on the test gear. These distance and timing estimates are provisional.

The controller sends no extra release input. The last R pulse expires normally, so a decision does not guarantee an arrow. A shot counts as an emergency only when the native recovery record confirms 95 motion value. The audit tracks interruptions, HP lost between the decision and launch, and losses during the following two seconds.

## Live results

Two sequential High Rank Guild hunts per freely moving monster used isolated saves. One extra Glavenus start timed out during camp preparation with zero plants and is recorded separately. All six scored hunts ended at the third faint.

| Monster | Plants | Emergency decisions | Emergency hits / launches | Full hits / launches | Interrupted plants | Net monster HP/min |
|---|---:|---:|---:|---:|---:|---:|
| Rathian | 6 | 0 | — | 4/6 | 0 | 20.79 |
| Rajang | 11 | 2 | 2/2 | 2/4 | 5 | 23.67 |
| Glavenus | 9 | 3 | 2/2 | 5/5 | 2 | 30.99 |
| Combined | 26 | 5 | 4/4 | 11/15 | 7 | 24.82 |

Rathian never met the early-release conditions during an eligible draw. Rajang took both emergency shots. On one, the hunter lost 82 HP between the decision and launch. On the other, the hunter took no damage through two seconds after launch. Glavenus interrupted one request 0.329 seconds after the decision. The four successful requests took 0.234 to 0.266 seconds to become shots. No unrequested emergency shots occurred.

Three interruptions occurred before the early-release window. Of the other four, one followed an emergency request, two occurred during the pull without a request, and one occurred at full charge. Three of those four were against Rajang. The timing estimates missed threats from Rajang motions 54 and 55.

## Comparison and limits

| Metric | Previous alternating policy, 3 hunts | Threat policy, 6 hunts |
|---|---:|---:|
| Hits / releases, including Arts | 14/21 | 15/19 |
| Hit rate | 66.7% | 78.9% |
| Releases per quest minute | 0.97 | 0.48 |
| Net monster HP lost per quest minute | 42.22 | 24.82 |
| Net monster HP lost per minute in the same area | 77.18 | 50.03 |
| Hunter lost HP within two seconds of launch | 3/21 | 9/19 |
| Quest clears | 0/3 | 0/6 |

The threat policy produced fewer shots per minute and higher accuracy. The sample sizes, attack sequences and starting monster HP differed. These runs do not isolate the effect of the controller on overall performance. All five full shots against Glavenus were followed by HP loss within two seconds. The next controller test should account for the delay until R expires and assess danger through the first opportunity to strafe. Keep weapon damage unchanged while testing those decisions.

## Verification

The previous native image and feedback DLL matched their pinned hashes. Its validation at two relocation addresses covers the 90-tick draw, armor boundaries, movement lock, post-shot movement and 24 unchanged damage fixtures. The median sampled time to ready was 3.000 seconds. All 15 full shots were precision releases at 195 motion value. All four emergency shots used 95. The maximum hunter position drift and settled tip drift were both zero across 24 sampled pulls. The largest tip displacement including initial settling was 0.1191 game units. No passive armor activation was observed in these six hunts.

The [audit data](Greatbow%20threat%20release.json) includes the individual launches, decisions, interruptions, comparison and excluded start. The private harness uses the pinned field recorder with `greatbow_threat90.instrument` and the existing `emergency90` build. To reproduce the checks from the Greatbow directory, run the following commands.

```sh
python -B tools/audit_greatbow_threat90.py <threat90-folder> "docs/Greatbow emergency release.json" report.json
python -B -m unittest discover -s tests -p 'test_*.py'
```
