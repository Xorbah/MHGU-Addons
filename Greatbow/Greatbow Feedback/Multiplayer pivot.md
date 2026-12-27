# Greatbow pivot under severe congestion

December 26, 2026 · MHGURecomp · [Per-shot measurements and test results](Multiplayer%20pivot.json)

**Bow rotation and launch direction passed in all 42 observer views.** Flight paths separated after launch, even on straight shots. The pivot fix removes the large directional error but does not guarantee identical impacts.

## What changed

With the previous build, four full turns in a two-hunter quest produced zero visible turn on the other client. The arrows launched about 35° off course in both directions. The first revision corrected the release but could show the old heading on the first planted frame, up to 70.05° off after a replant.

The shooter now sends a bounded signed angle over the reliable connection while aiming and again at release. Each observer checks the source, draw and plant before applying the angle around the fixed tip. The bow starts at the planting heading even while the replicated body is still turning. Aim updates cannot confirm shots or deal damage. The slow draw, movement lock, pivot limits and native projectile physics are unchanged. Use the updated module on every client.

## Live test

Three local game clients with separate test saves joined Hub quest 10101, Jurassic Frontier Harvest Tour, Area 1. Scripted inputs fired seven volleys with the host and both guests shooting Greatbows. These included turns to both 35° stops, partial turns, straight shots, replants and a direction reversal during the last draw. Each shooter had two observers.

Both guest links had 950 ms of UDP delay each way, a 950 ms UDP blackout every 3.1 seconds and 65 ms of TCP delay each way. The relay recorded 134 and 143 dropped UDP packets. Reliable traffic remained available. All three clients logged seven outgoing shots and 14 unique remote shots with matching native counters and zero skips.

| Measurement | Pivoted | Straight |
|---|---:|---:|
| Shots / observer views | 15 / 30 | 6 / 12 |
| Maximum release angle error | <0.0001° | <0.0001° |
| Maximum initial horizontal velocity angle error | <0.0001° | <0.0001° |
| Median observed launch delay | 164 ms | 141 ms |
| Median flight heading difference | 0.93° | 1.09° |
| Largest flight heading difference | 3.55° | 2.87° |
| Median 3D separation at 1,000 units | 19.16 units (26 views) | 22.65 units (12 views) |

The median delay for a turn to appear was 141 ms, measured at matching 5° increments. All 42 first planted headings were within 0.0001° of the plant direction. Across 5,800 draw samples the finished mesh stayed within 0.003° of the observer’s applied aim. This measures alignment after network delay. On the reversal, all six views showed a turn of roughly 24–26° before returning to about 9–10° at release.

## What remains

The largest divergence was client 2’s third shot as seen by client 3. Both were guests. Both started at 142.31°. Later the shooter measured 141.33° and the observer measured 145.45°. The next step is to trace the native mid-flight direction change and compare impact locations before changing flight behavior. These trials did not test damage, identical hit registration, a fourth player or a public internet connection.

## Measurement notes

[The recorder](pivot_net_trial.py) sampled each client's bow transform, native projectile position and velocity. [The reviewer](review_pivot_net.py) matches clean, equal shot counters and uses the attachment logs for the exact release frame. The first and last valid horizontal positions define flight heading. Separation uses interpolated world positions at equal forward ranges from the shooter's first sample. Short flights contribute only where both traces cover the range. Samples after projectile storage was recycled included near-zero memory values and were excluded. One such sample had inflated a straight-shot error to 22.53°.

All 19 feedback checks and six link checks passed. All clients and the relay exited cleanly. The tested DLL was installed in the Greatbow and Circular HUD module folders and the Greatbow launcher check passed. The linked data includes the build hashes, shot bindings and regression output.
