# Four-hunter Greatarrow impacts

On December 26, 2026, four MHGURecomp clients hunted a freely moving Great Maccao on Jurassic Frontier Harvest Tour (10101). **All seven hits with the party together produced one matching impact per client.** Both the host and all three guests landed hits. One additional hit occurred while hunter 3 was in Area 6. Only the three hunters in Area 5 received that effect. No effect replayed for hunter 3 on returning.

| Check | Result |
|---|---|
| Launches by hunters 1 through 4 | 4, 4, 5, 7 |
| Remote arrow flights | 60 of 60 recorded |
| Matching impact positions with four present | 7 of 7 hits, 28 of 28 positions |
| Impact with one hunter away | 3 of 3 expected positions, no effect in the other area |
| Extra or duplicate impact effects | 0 |
| Maximum launch position difference | 0 world units |
| Maximum launch velocity difference | 0.00000547 units per simulation step |
| Largest horizontal heading difference | 0.000089° across 46 measurable paths |
| 3D separation at 1,000 units | Median 2.66, maximum 11.93 world units across 22 paths |

## What matched

For the host's fourth arrow in Area 8, all four clients recorded the point **(−733.643982, 168.910004, 1047.74622)**. The shooter logged the native spark position. The three observers logged the coordinates passed to their effect routines. The camera and the moment the effect appeared varied across clients. Hunter 4 played hunter 3's first hit 5.765 seconds after queuing the contact. The test measured effect calls, without comparing screen pixels or measuring audio output.

The module now keeps the Greatarrow's intended launch speed tier and uses consistent lateral and drag rolls for linked multiplayer. The shooter sends a full-precision world point for a confirmed monster hit. Each observer checks the session, shot, area and monster before playing the effect once. This message carries no damage. Use the updated module on all clients. The slow draw, planted movement lock and pivot controls are unchanged.

## Test conditions and limits

Four independent game processes on one Windows PC used separate test saves, one Nightwatch and three Frosttusks. Scripted controller inputs drove the hunters. A local relay added 950 ms in each direction for UDP, a 950 ms UDP blackout every 3.1 seconds and 65 ms in each direction for TCP on each guest link. The relay stayed active from entry into Area 5 through the final contact in Area 8. This was a combat test on a gathering quest, with no claim of a quest clear or a public internet trial.

Clients still integrate gravity on their own frame schedules. Intermediate arrow heights can differ. The distance check interpolates positions at equal forward range, using only flights long enough to reach 1,000 units on both clients. The previous [pivot trial](Multiplayer%20pivot.md) measured median separation of 19.16 to 22.65 units under different conditions. Short flights can end before a second direction sample. This test covers confirmed monster hits and does not establish identical terrain collisions.

## Reproducing the comparison

Run `python review_flight.py <trial-directory>` after a single traced four-client quest. The reviewer reads the four client logs and the relay log. It compares each native contact with the corresponding owner and observer positions, using shot bindings to reconcile local counters. Only an explicit contact trace with a different area qualifies an observer for exclusion. Negative controls rejected a missing, duplicate or moved effect, an unsupported exclusion and a run without relay evidence.

[Per-hit coordinates and run data](Multiplayer%20flight.json) use zero-based slots. Each entry in `area_xyz` lists that client's effects as pairs of area and XYZ coordinates. An empty list means the client played none.
