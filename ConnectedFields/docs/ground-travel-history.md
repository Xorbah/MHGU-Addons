# Earlier ground travel trial · build 10

[Current results and limitations](ground-travel.md)

Great Maccao ran from Area 1 through 2 and 4 to 5, then made the return journey in the same two-hunter hunt. Both trips were responses to migration command 2/100. The game supplied locomotion, collision and the decision to leave. The controller supplied short steering targets. It did not write the actor's position or force a quest outcome. The existing multiplayer position correction remained active.

![Great Maccao's recorded path and elevation](ground-return.svg)

## Live pursuit on MHGURecomp 0.22.2

Gunnar and Lyra intercepted the initial patrol in Area 2 during the one-star *Boot to the Head* quest. They fought into Area 1. At 787 of 1,460 HP the first migration attempt stepped about 71 units below its expected approach. The controller released the run. A later migration request at 608 HP successfully selected the route home. Both hunters pursued it as it moved between clearings.

| Measurement | Area 1 → 5 | Area 5 → 1 |
| --- | ---: | ---: |
| Host frame range | 20,900–22,189 | 22,345–23,708 |
| Elapsed time | 43.1 s | 45.7 s |
| Consecutive host positions | 1,290 | 1,364 |
| Horizontal distance | 44,138 | 47,291 |
| Largest horizontal step | 59.79 | 62.77 |
| Largest vertical step | 63.18 | 61.61 |
| Consecutive guest frames with native running steering | 1,286 | 1,361 |
| Mean matched position difference | 3.73 | 4.31 |
| 95th percentile of position difference | 8.51 | 8.91 |
| Largest position difference | 10.49 | 41.81 |

Distances use game units. The frame-by-frame records show one actor and an uninterrupted native running action per trip. With the two clients on one PC, the guest steering callback can run only while the game has already started that action. The independent action sampler showed the guest running on 354 of 354 checks and 370 of 371 checks respectively. It left a 22-host-frame gap on the return. The direct guest trace covered that interval. On 28 frames the next host publication arrived between steering and drawing, and both records belong to the same session. No movement samples were interpolated. Camera visibility and foot placement through the whole trip remain unverified.

## Changes

- Preserve the home clearing across interrupted patrols and retries. A fresh escape can go home after a hunter intercepts a run. An ordinary patrol only earns the same option by reaching the clearing.
- Use the widened Area 1 approach grid and two checked strips beside its eastern wall. Recognize the separate lower floor near (1688, 2445) only within the measured overlap.
- Check modestly longer native strides against the route before releasing control. The controller can keep steering for a 160–210 unit step only on a consecutive, forward-moving frame with a supported straight line. The audit keeps its original 160-unit limit. The successful trips above stayed well below it.
- Ignore unrelated species and quests. Two older solo recordings show Tetsucabra already reaching Area 2 from Area 3 under its own action. Its burrow behavior remains native.

## Scope and limitations

The preview is limited to Great Maccao in local two-hunter quest 10106 on the connected night map. It targets the destination clearing. It may release control on an unsupported shelf, a long frame, a stall or another AI action. The first outbound patrol in this hunt also needed a restart after a large step. At the Area 5 bend, different floor choices in the offline model still give different results. Watch for a vertical step there, especially under load.

The initial combat test on the previous build captured 103 escape requests at 29 distinct starts, down to 200 HP. The revised controller selected home on all 103 recorded inputs. The aligned upper-floor model passed all 232 trials from those positions, 72 approach trials, 64 original reverse trials and 48 station-to-station trials. These are offline checks. The alternate nearest-floor model still loses the Area 5 support near the final bend.

## Combat and low health

The two hunters had 60 overlapping melee and bowgun input samples at melee range. That counts commands, without assuming each attack connected. Both pursued the two successful migrations. After Lyra fainted for a second time, she stayed in camp and Gunnar fought on. The game issued no further migration request below 608 HP. Both clients' final movement records showed 56 HP, although the last paired input sample was one HP apart. We ended the isolated test there without a quest clear. A migration newly triggered at critical health remains unverified in live play.

In the full combat recording the sampled HP readings matched in 8,227 of 8,678 pairs. Some large position differences appeared during stalls and fighting, outside the two completed trips. On the first patrol a 276.61-unit horizontal step caused the controller to release the run in Area 4. The game requested another patrol and the hunters intercepted it in Area 2. The preview still needs work under uneven frame timing.

## Using the preview

Start **Local Ground Travel - Host.cmd** and **Local Ground Travel - Guest.cmd** on an already configured local test installation. Post the one-star *Boot to the Head* quest in Local Play. Use both preview launchers together and close the two profiles before switching launchers. The regular Sync Trial and solo launchers remain unchanged.

See the [build and replay instructions](../Tools/Expedition/trek/README.md) and [quest 303 controls](../Tools/Expedition/trek/TETSU_32.md).
