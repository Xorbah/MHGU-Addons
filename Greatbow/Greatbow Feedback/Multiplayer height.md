# Greatarrow flight height at 30 and 60 FPS

On December 26, 2026, four MHGURecomp clients hunted a freely moving Great Maccao in Area 5 of Jurassic Frontier Harvest Tour. All four hunters landed hits. Each of the six confirmed contacts played at the same world position on all four clients, once each.

| Measurement | Result |
|---|---:|
| FPS targets during combat, in party order | 60, 30, 60, 30 |
| Launches per hunter | 4, 9, 7, 6 |
| Remote playbacks | 78 of 78 |
| Remote playbacks across different FPS targets | 52 |
| Missing flight traces or duplicate effects | 0 |
| Matching contact positions | 24 of 24 |
| Post-movement positions sampled | 1,719 |
| Largest height error against the shooter's reference arc | 0.000100 world units |
| Maximum launch position difference | 0 world units |
| Maximum launch velocity difference | 0.000008 units per simulation step |

## What changed

GU starts gravity on a frame boundary. A long frame crossing that boundary can produce a different vertical velocity for the rest of a flight. The linked Greatarrow now uses actual horizontal travel to evaluate one 60 Hz reference arc, including the four-tick interval before gravity. GU still advances the horizontal position and performs collision checks. The plant, draw, movement lock, pivot and hit-confirmation queue are unchanged.

The first mixed-rate run also exposed a difference in speed selection. For the third hunter's fifth release, the two 30 FPS clients used 48 units per step and the two 60 FPS clients used 60. That run failed the reviewer. The revised code selects the speed from the weapon family and Hunter Art saved for that release. A fixture checks the recorded slow vector. In the repeat run the third hunter's fifth release included a roughly 30° turn, and all four speeds rounded to 60.

## Measuring a curved path

The primary check advances the shooter's launch state one 60 Hz tick at a time, separately from the game's distance calculation. It compares every recorded post-movement height with that reference at its own horizontal range. The worst difference was 0.00009964 units. The same check on the failed run found a 176.8-unit error.

For comparison, the [previous flight test](Multiplayer%20flight.md) connected adjacent samples with straight lines. Its median 3D separation at 1,000 units was 2.66 units, with a maximum of 11.93. Repeating that calculation on this run produced a median of 0.142 and a maximum of 2.852 across 43 comparisons. Straight segments approximate a falling arrow differently when clients sample at different times. A separate local quadratic fit to the post-movement samples at 1,000 units gave a median vertical difference of 0.000087 and a maximum of 0.00615 across 44 comparisons. The post-movement traces include the final integration step, so they can reach ranges absent from the pre-movement traces. Short flights contribute only where samples bracket a measurement.

## Scope and reproduction

These were four independent local Windows game processes with disposable saves, scripted controller input, one Nightwatch and three Frosttusks. The guest links used 950 ms of UDP delay each way, 950 ms of UDP blackout every 3.1 seconds, and 65 ms of TCP delay each way. The relay logged both delay and dropped packets. The test covers combat, including repeated plants and pivoted shots. It does not establish identical wall-clock playback, pixel-perfect rendering, all Hunter Arts or public internet behavior.

Use matching builds. Run `python review_height.py <trial-directory>` on a single four-hunter quest recorded with Greatbow tracing enabled and stable frame targets during combat. The directory must contain the four client logs under `p1` through `p4` and `relay.log`. The reviewer also runs the [contact checks](review_flight.py). [Full measurements and impact coordinates](Multiplayer%20height.json) use zero-based slots. Raw logs and saves are excluded.
