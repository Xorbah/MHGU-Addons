# Jurassic Frontier · Ground travel and two-hunter pursuit

## Current preview on 0.22.2

Use Ground Travel on both clients. The installed pair uses stage 17 and controller 19 with private page v8. Existing v7 clients must close before switching. The ordinary field launchers remain unchanged.

### Two live hunts and a controller 19 patrol

Both hunters attacked in *Boot to the Head*. The first hunt reached Quest Rewards on both clients. The second ended after three faints. Both clients still showed 90 HP on the monster. During that second hunt the closest pair of credited hits below 20% was 1 ms apart.

| Controller | Max HP | Final HP on both clients | Overlapping attacks | Hit pairs within 100 ms | Overlaps at ≤20% | Hit pairs within 100 ms at ≤20% | Migration requests at ≤20% |
|---|---:|---:|---:|---:|---:|---:|---:|
| 17 | 1280 | 0 / 0 | 72 | 1 | 24 | 0 | 0 |
| 18 | 1400 | 90 / 90 | 143 | 20 | 42 | 3 | 0 |

The overlap count comes from controller inputs. A hit pair requires the game to accept a hit from each hunter within 100 ms. The low-health band uses 20% of the maximum seen in that hunt. Neither monster requested a new area while in the band. **Critical-health migration remains unverified.** No HP changes or forced departures were used to produce these results.

The first hunt exposed a late restart that rolled the guest back by 1,235 units. A later recovery jumped 17,381 units. Controller 18 checks for that reset using two already accepted positions and the original run start. Its opening patrol brought a separate problem to light. The first steering frame moved 171.85 units before the usual limiter had a previous steering position. A later 163.60-unit native stride was shortened to 156.00, confirmed on the guest's final draw. The game changed actions before that patrol reached its destination.

### Changes in controller 19

* Use the previous guest position at the original start to limit the first accepted steering step. The recorded case now measures 156.00 units in replay. The pre-blend position was reconstructed from rounded positions and the accepted blend distance.
* Keep grounded recovery on the west bank in Area 2. Two consecutive replayed positions fit the floor and remain below 160 units from both the native and previously visible positions. The estimated 25.76-unit dip is gone in that replay. Extending the same correction onto the adjoining slope would risk delaying ordinary synchronization.
* Keep the delayed-start and combat guards narrow. Both the 594-unit and 1,235-unit restart cases pass their offline replays. The latter uses an inferred transition between sampled actions. The exact attack and recovery sequence has yet to repeat live on controller 19.

The controller 19 test left both hunters at camp. Great Maccao completed 5 → 4 → 2 → 1 and returned along the same route. Both clients passed the movement checks in both directions. The largest guest steps were 48.85 and 68.59 units across 1,353 and 1,298 measured intervals respectively. No interval exceeded 160. A third run started at full health during shutdown. The recording ended after 98 owner samples, so that attempt has no arrival result.

No delayed-start correction fired in these sessions. Controller 18 recorded five occasions where it had enough history to watch for a late reset. The controller 19 patrol needed no corrective steps. Neither the delayed-start fix nor the attack correction has been verified against a live recurrence. Severe stalls and action changes remain risks. This preview is suitable for testing.

The [machine-readable results](ground-travel-build.json) include all attempts, including cancellations, and the tested build hashes. A fresh build from the staged sources matched the installed code and data after normalizing relocation addresses and timestamps. The 60 Python tests, both native test programs, 103 retreat selections and four launcher checks passed. The project includes source, build instructions and replay inputs. Game data, private profiles, screenshots and locally built modules stay on the test machine.

### Live two-hunter hunt on build 15

Both clients reached Quest Rewards. Gunnar and Lyra had 197 overlapping attack windows. Eight pairs of accepted hits were within 100 ms and the closest were 2 ms apart. Below 20% HP both hunters contributed damage, with 34 overlapping input windows and no pairs of credited hits within 100 ms.

| Requested route | Starting HP | Owner poses | Matched guest frames | Largest guest step | Movement check |
|---|---:|---:|---:|---:|---|
| 1 → 2 → 4 → 5 | 609 | 1,102 | 1,099 | 117.21 | Missing steering evidence at guest frame 24,049 |
| 5 → 4 → 2 → 1 | 607 | 1,184 | 1,181 | 147.39 | Passed |

Neither request occurred in the 20% test band. Both clients recorded ten monster poses within 0.005 units of the revised Area 2 shoulder during a subsequent chase. The earlier attack and camera line did not repeat. This is a local test build. Stalls, repeated action changes, missing steering evidence and the separate 8.88-unit edge at overlapping native floors remain relevant.

### Follow-up build 16

The previous opening patrol exposed a 594.28-unit backward jump. The guest replayed the start of a run after it had already followed the owner down the approach. Build 16 checks for this exact transition and requires consecutive ground samples on a verified run. The recorded-input test now advances 51.20 units and rejects 22 unrelated or stale scenarios. Pose checks use actual positions. A missing steering hint remains a gap.

The Area 2 scenery now follows the native crease in both adjoining meshes, including the thin fern layers. The walkable ground and projectile shell are unchanged from build 15. A separate art pass lowered the two raised tips of the rock near the bank. See the [reproduction and verification commands](../Tools/Expedition/trek/README.md).

On build 16, a separate two-client patrol started with both hunters at camp. The host stopped steering after a 308.13-unit horizontal discontinuity, restarted eight frames later and traversed 5 → 4 → 2 → 1 in 979 consecutive poses. The guest matched 967 frames. There were two breaks in that evidence and two drawn steps above 160 units. The late-origin correction did not trigger. This short patrol verified loading, movement and a native retry. It did not verify a second quest clear or an uninterrupted paired patrol.

## Historical low-health run on build 13

Both clients reached Quest Rewards in the Iris two-hunter hunt. The game requested a migration from Area 2 to Area 1 at 180 of 1,400 HP. The controllers logged 57 overlapping attack windows, including 11 below 20% HP after the departure. The 20% threshold is a test band. The exact condition used by the game is unknown. Both hunters contributed damage in that band before departure. Neither landed a recorded hit in the final five seconds before the request or during the run.

The host passed the full route check with 265 consecutive poses. The guest matched 258 native frames, with two gaps inside the matched sequence and a late start. One 175.44-unit movement exceeded the 160-unit limit after a delayed frame. The strict two-client check failed. Severe stalls also interrupted the opening patrol. Use this build as a local preview.

This hunt used the first shoulder rebuild. The revised entrance lowers the measured chase step from 41.32 to 4.29 units in the packed collision. Lyra crossed the new slope. A separate attack passed below the slope briefly. The exact old line has no identical live replay. A small native lip and a dark triangular edge remain near the rock.

Controller 14 added two bank cells in both directions after fourteen requests from the same unsupported location in controller 13. It limits consecutive patrol restarts without delaying the first retry or an escape. It passed the offline cell, controller and route tests. The live observations above used controller 13.

## Previous round trip

Great Maccao completed both legs of **1 → 2 → 4 → 5 → 4 → 2 → 1** in the preceding paired preview. The largest vertical step at the Area 5 bend fell from 63.18 to 20.38 units going in and from 61.61 to 17.30 coming out.

In the two earlier hunts below, both hunters landed hits in the last fifth of the fight. Neither hunt produced a migration request during that period. The new test did.

![Area 5 elevation in the earlier hunt and previous build](ground-bend.svg)

## Earlier combat results

Gunnar and Lyra used separate local clients and isolated test saves. Automated controls issued regular melee and bowgun inputs. Neither hunt forced a retreat, modified HP or relocated the monster for the test.

| Measurement | First hunt · build 11 | Second hunt · build 12 |
| --- | ---: | ---: |
| Starting HP | 1,400 | 1,340 |
| Low-health band | 1–280 | 1–268 |
| First observed HP in that band | 275 | 268 |
| Overlapping attack input windows, entire fight | 212 | 288 |
| Overlapping attack input windows in the band | 26 | 20 |
| Confirmed melee hits in the band | 79 | 79 |
| Confirmed guest damage reports in the band | 9 | 2 |
| Closest melee and guest damage events in the band | 63 ms apart | 98 ms apart |
| Migration requests in the band | 0 | 0 |
| Result | Cleared, monster at 0 HP on both clients | Failed on the third faint, monster at 79 HP |

Timing measures when the owner accepted the hits. An overlapping input window alone cannot establish damage, and the remote report does not identify ammunition subtype. These findings establish simultaneous pressure and closely timed hits. Neither recording shows two hunters damaging a critically wounded monster while it migrates.

In the first hunt, heavy pauses interrupted the initial patrol. After the test controller stopped on a transient menu state, we resumed combat on the same pair. Both clients reached the rewards screen. The first capture had two transport restarts. Matching by epoch and sequence paired 463 of 464 individual events for 1,396 points. A separate four-point neutral recap accounted for the remainder, without credit to either hunter.

The second hunt ran without screenshot bursts during combat. At low health it included six-second breaks between sets of paired attack combinations so the game could react. Lyra rejoined from camp twice. The third faint ended the quest. All 479 damage events matched for 1,261 points. The guest had five unbound startup draws, followed by a single shared epoch for both migrations and all combat. At the results transition the sampler stopped on the first row without an owner. That last row is excluded from the verifier. The chart ends at the third faint.

## Live ground travel

The first patrol crossed Areas 4 and 2 from Area 5. The game interrupted it near Area 1. Both hunters engaged. Great Maccao then requested migration from Area 1 at 1,180 of 1,340 HP. The game continued to report the single merged room. Connected Fields used the same actor’s earlier outbound trip to choose the return to 5. The second migration started 2.5 seconds after arrival at 1,179 HP.

| Earlier paired test | 1 → 2 → 4 → 5 | 5 → 4 → 2 → 1 |
| --- | ---: | ---: |
| Host frames | 11,232–12,564 | 12,639–14,039 |
| Recorded travel time | 44.53 s | 46.82 s |
| Consecutive host positions | 1,333 | 1,401 |
| Consecutive guest steering frames | 1,333 | 1,401 |
| Horizontal distance | 44,688.5 | 47,428.4 |
| Largest horizontal step, host | 52.61 | 56.06 |
| Largest horizontal step, guest | 48.10 | 62.60 |
| Largest vertical step, host | 20.38 | 17.30 |
| Earlier hunt’s largest vertical step | 63.18 | 61.61 |
| Mean position difference | 3.85 | 4.55 |
| 95th percentile of position difference | 9.03 | 8.35 |
| Largest position difference | 32.27 | 35.85 |

Distances use game units. Both journeys had a continuous native run, unchanged actor and action, and a recorded arrival. A separate 110-second check covered the turn between them and the subsequent chase. The host recorded 3,291 consecutive draws and the guest recorded 3,300. Neither had a missing frame or a three-dimensional step above 63 units in this interval.

On the first migration the monster approached the Area 1 shelf from a different starting position than in the earlier hunt. The new path passed west of the drop. The largest vertical change before joining the main route was 7.20 units. At Area 5 the steering target now bends away from the overlapping edge in both directions. The two largest vertical steps at the bend fell by 68% and 72%. The controller changes steering and run distance. The game handles movement and collision. The existing multiplayer corrections remain active.

## What the tests cover

- The Area 1 approach table changes two directions. Across 19,755 linked cells, every center retained a connection. Both modeled floor choices passed all 28 recorded Area 1 regression cases and all ten local Area 5 bend cases at the nominal steering setting.
- The offline sweep has 4,354 rows across seven combinations of turn rate, speed and floor choice. This total includes intentionally difficult cases. The nearest-height simulation can pick the wrong surface where the route from 4 to 2 crosses another deck. Earlier live crossings and both trips above followed the upper support. No terrain was moved to force agreement with that model.
- The first trial had repeated pauses. The follow-up tests replay five recoverable examples, including a single delay that produced two long native steps. Missing frames, changed action serials, excessive sideways movement and unsupported heights still release steering. Any raw step over 160 still fails the uninterrupted-run audit. There were no such steps during the two complete migrations above, so live recovery after that precise delay remains unverified.
- The ground routing preview is limited to Great Maccao in the same-PC two-hunter night quest 10106, *Boot to the Head*, on MHGURecomp 0.22.2. The regular field and other species retain their existing behavior.

## Using the preview

Start **Local Ground Travel - Host.cmd** and **Local Ground Travel - Guest.cmd** on an already configured local installation. Post the one-star *Boot to the Head* quest in Local Play. Use both preview launchers together. The regular Sync Trial and solo launchers remain unchanged.

[Build and replay instructions](../Tools/Expedition/trek/README.md) · [Earlier live results](ground-travel-history.md) · [Quest 303 controls](../Tools/Expedition/trek/TETSU_32.md)
