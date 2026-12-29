# Jurassic Frontier multiplayer playtest

## Elm and Cedar

The current [Elm paired module](../Review/Expedition/Elm/Installed.json) uses the [Cedar stages](../Review/Expedition/Cedar/Installed.json). The solo modules remain the same. Two packed models changed visually. Eleven Area 4 corners now meet the bank, and two Area 5 corners taper the overhead trunk. The three variants retain identical collision and quest data to their respective predecessors.

[Hazel](../Review/Expedition/Hazel/Installed.json) added a stationary Area 5 HP check and a measured departure. [Cedar](../Tools/Expedition/cedar_flight.py) checks two distinct approaches on the 613-unit deck. [The chart correction](../Tools/Expedition/cedar_chart.h) can replace a high marker on the first two grounded draws without moving the actor. [Elm](../Tools/Expedition/elm_ground.h) checks a specific old position and old HP together before ordinary recovery consumes the discrepancy. It selects only the current verified owner position. It does not create a damage event or change the normal HP calculation.

The completed two-hunter **Hazel** run on quest 10106 took **29:43.90**. Five flights, two guest faints, the objective, both results screens and both names back in the local hub were observed. Lyra rejoined after one faint and stayed at camp after the second. The nearest confirmed melee and remote reports were 163 ms apart. All 11 remote reports, worth 76, matched owner HP drops and guest changes. The final neutral point counted once. There is no same-frame proof.

All 873 recorded events reached the guest, totaling 1,453 of 1,460 native HP lost. A separate 570 to 563 loss crossed a 501.885 ms gap in owner publications. The reason for the missing receipt is consistent with a reset but cannot be confirmed from these logs. The strict damage and session verifiers remained incomplete. Observed quest completion and complete damage accounting are separate checks.

The fourth flight showed real westbound takeoff lag. The fifth largely trailed by one owner publication. First matched touchdown differences on these flights were both below one unit. A separate same-HP replay reached 2,360 units before normal recovery. Neither case qualifies for Elm. The recorded-pose replays model some inputs. A short scenery walk cannot verify these combat paths. Obtain fresh paired footage and continuous owner and guest logs before declaring them resolved.

On the latest Elm build both isolated clients joined the same local hub and walked from camp through Areas 1, 2 and 4 to 5. Both stayed in one game room, reached the target views and exited cleanly. The hanging tab is gone in the two camera samples. A thin edge remains below the Area 4 trunk, and the Area 5 entrance has a visible change in ground color. There was no combat clear on this short run.

Run `python -B -m unittest test_hazel_hp test_hazel_flight test_cedar_chart test_cedar_flight test_elm` from `Tools/Expedition` with a C11 compiler. Compare the projection and chart callbacks, the packet actually drawn, and both native readings for the same owner publication. Record stale positions at equal HP separately.

## Birch monster synchronization

**Gunnar and Lyra both cleared Boot to the Head in 13:57.68.** Both clients showed Quest Complete, awarded items, updated Great Maccao's record and returned to the same two-player hub. The private test used the 30 FPS night Sync Trial on one PC. The clients ran at variable speeds under load. Ordinary day and night play are unchanged.

### What changed

A part counter can advance even while the monster stays at 1 HP. [Birch](../Tools/Expedition/birch_floor.h) now waits for the owner to confirm the last point when a contact begins and ends at 1 HP. A direct kill stays immediate. Pending credit expires when the owner still reads 1 after 90 ms, and an observation older than 180 ms cannot authorize it. If overlapping candidates make the source uncertain, a confirmed loss gets one unassigned point. This changes damage numbers and their receipts. The game still decides damage, death and quest progress.

The [guest map](../Tools/Expedition/birch_chart.h) can use a newer owner position for one draw in Area 5. The actor, receipt, previous position, monster status and native coordinates must agree. A [separate check](../Tools/Expedition/birch_end.h) can suppress a stale status meter after the map has already hidden the same target and an independent owner read confirms zero. Neither writes monster HP from the renderer.

| Check | Result from the full hunt |
| --- | --- |
| Damage | Both clients queued all 434 events in order. 347 melee hits totaled 463 and 87 ranged reports totaled 757. The sum matched the full 1,220 HP drop with no missing, repeated or unexplained points. |
| Concurrent attacks | Eight melee and ranged pairs were within 100 ms with preceding inputs from both hunters. Two shared an owner draw interval. The closest pair was 4 ms apart. |
| Recovery | After Lyra fainted, receipt tracking resumed at the same sequence after 3.159 seconds. All ten observed publication pauses returned to normal tracking. Four preserved position history. None required the rare long rewind correction. |
| Last point | Hit 434 waited 30.21 ms and was credited once. The guest map hid the marker 24.78 ms after the first observed owner zero publication. Guest HP still read 2, so the one-HP meter guard stayed inactive. The next draw read zero, 53.95 ms after publication. |
| Movement | Across 8,603 guest draws with a host draw within 10 ms, the median 3D gap was 1.74 units and the 95th percentile was 35.08. The vertical 95th percentile was 1.57 units. The largest 3D gap was 649.34 units. The final four seconds of live position readings matched exactly. |
| Guest map | Three one-frame corrections matched the corresponding owner draws. Distances to the native position fell from 10.35 to 1.71, 57.11 to 2.19 and 48.82 to 9.24 units. |
| Rendering | Gunnar submitted 407 damage numbers, Lyra 226 and both submitted 207 in common. All 434 expired on both sides. Offscreen and projection flags account for labels without a submission. Draw commands do not prove pixel visibility. Neither log contained a Vulkan error. |

### Verification and limits

There were seven temporary upward changes in guest native HP between movement processing and the chart read. A monitor comparing consecutive draws caught four of them. Six resolved through ordinary tracking, and the seventh used the existing ground recovery. The longest observed delay to correction was 52.521 ms. No hit receipts appeared in the affected intervals. The precise native writer remains unidentified. The 125-unit separation in the final paired read occurred during the death animation with both HP readings already zero.

The older quest verifier expects small-monster synchronization messages. These were disabled in the two test profiles, so its result remains incomplete. We separately matched both local connection logs from the initial join through the hub return, checked 5,920 paired native samples and inspected the results and both hub rosters. Neither a remote network nor an inter-area flight was tested. The large Area 5 rewind and the repeated contacts at 1 HP remain replay cases. On the earlier 1,340-HP hunt, a callback replay withheld four disputed points and kept the finishing hit. The original 1,344-point record is unchanged.

To inspect a closed pair, use the original owner and guest logs in that order with [birch_draws.py](../Tools/Expedition/birch_draws.py) and [alder_submissions.py](../Tools/Expedition/alder_submissions.py). Run [birch_queue.py](../Tools/Expedition/birch_queue.py) with the same two log files followed by the original Clear.json. It retains the original queue check's rejection of a possible mixed session. The 16 unbound guest draws all occurred at full HP during startup. The new check matched the first active guest draw to its ground publication and verified all 434 contacts against the unchanged packet, anchor and timing rules. It rejects a second session, an unbound draw during combat or an attack before either seat was ready.

## Alder monster synchronization

The preceding Alder build added a bounded Area 5 position correction, read-only HP checks and per-event damage traces. The ordinary day and night builds are unchanged. The trial remains experimental. Both sessions below ran on one computer using independent disposable profiles. Neither tests a remote connection.

### Live check on the Alder build

Two isolated clients started the 30 FPS night Sync Trial on one PC. Gunnar and Lyra attacked Great Maccao in Area 5. This was a targeted combat test. I stopped after the damage and pause checks, with the monster alive at 1,073 HP in both games. Both clients then exited normally. Neither log recorded a Vulkan error.

| Check | Observed result |
| --- | --- |
| Monster HP | Both fell from 1,400 to 1,073. No increase appeared in either draw stream. |
| Damage | Both clients queued all 106 events. The 88 melee hits totaled 164 and 18 ranged reports totaled 163, matching the 327 HP drop. |
| Rendering | Gunnar submitted 103 numbers and Lyra submitted 29. Both submitted 27 of the same events. All 106 expired on each client. Every number without a submission had an offscreen or projection flag. |
| Positions | Among 3,358 guest draws with a host draw within 10 ms, 95% were within 29.5 units in 3D and 1.2 vertically. The largest 3D gap was 587.4 units. |
| Natural pause | Publication 6286 went stale for 209 ms. The first resumed position matched exactly and normal tracking accepted 6289. Alder did not force a move. |

### Completed hunt on the preceding Larch build

Both results screens showed **22:25.46** for Boot to the Head. Gunnar used Dual Blades and Lyra used a Light Bowgun. Nine melee and ranged pairs arrived within 100 ms of each other with preceding inputs from both hunters. Two pairs fell within the same owner draw interval. Lyra fainted twice. The damage stream resumed after 2.355 and 2.352 seconds respectively. After her second faint Lyra stayed in camp, and Gunnar finished the hunt in Area 2. Both screens showed Quest Complete and both hunters returned to the same hub.

The local session used two isolated 30 FPS profiles on one PC, with small-monster synchronization off. All 10,864 paired reads kept the same owner and follower. Among 16,421 guest draws paired to the nearest host draw within 10 ms, the median 3D gap was 1.2 units. The 95th percentile was 32.2 units in 3D and 1.86 vertically. No such pair exceeded 1,400 units. There was one 32 ms guest HP reversal from 22 to 23. Both games exited normally with no logged Vulkan error.

- **Ground recovery.** A natural 184 ms pause in Area 5 had an 18.9-unit gap before the pause and a 246.3-unit gap afterward. Ordinary tracking recovered by publication 6831. The replay declined intervention. In Area 4 both views agreed on the stationary monster near the eastern edge. It moved again when the hunters backed west.
- **Flight.** At 1 HP Great Maccao flew from Area 4 to Area 1. The last ground position was 186 units away from the recorded departure in Z, outside the correction's gate. The first grounded draws were 23.541 ms apart and differed by 0.6601 units. The guest's position reference was stale for two draws. Slower polls compared different phases of the descent and showed a 605.6-unit gap. The first poll within a unit came 359 ms later. Normal movement handled this variation. The two original flight corrections still need a live trigger.
- **Damage.** Both logs contain 768 matching events, with 713 melee values totaling 859 and 55 ranged reports totaling 485. Their sum of 1,344 exceeds the measured 1,340 HP loss by four. Events 764–767 were single-point melee hits while both monsters stayed at 1 HP. Across that interval each client had 307 direct HP reads and 317 matching markers. The final event, 768, preceded zero on both clients. Keep those four hits in the raw record and exclude them from claims of additional HP loss.
- **Final hit.** The guest received event 768 two milliseconds after the host logged it. The first zero marker reached the guest while its native actor still read 1 HP. The first native zero readings were 105 ms apart. One paired poll read 0 and 1, then both read zero on the next poll 117 ms later. These intervals describe samples. They do not measure the exact time at which the game changed HP.

**The game awarded the clear. The strict synchronization check stayed incomplete.** It requires reconciled damage, simultaneous zero polling and session evidence unavailable with small-monster synchronization disabled. The supplemental checks describe what happened without changing that verdict.

### Area 5 ground recovery

In an earlier hunt, both clients showed 706 HP but the guest briefly repeated old positions about 2,000 units from the owner. Alder keeps at most one second of confirmed history across a short pause. Normal movement must first bring the guest back into agreement. The owner must then hold steady for at least 0.20 seconds with four confirmed readings and fresh marker evidence. If the guest replays two distinct old positions in order, Alder can move it once to the **current** owner position. It checks the actor and status positions again after the move. The new correction changes neither health nor the monster's action.

In a reconstruction of that incident, the installed code recognized old samples 13707 and 13710, corrected a 2,006-unit gap at sample 13800 and left HP at 706. The later single matching point did not trigger another move. Fourteen altered cases ran through the same follow code without a correction. The original recording lacked some status readings and intermediate movement, so the successful case uses modeled inputs. A natural repeat still needs to show the two old positions, a verified correction and continued agreement on subsequent draws.

### Health and damage evidence

A second check matched the two previously unresolved damage records in the earlier hunt to melee queue entries. That accounts for 523 melee events worth 650 HP and 65 ranged reports worth 570 HP. Both totals were already included in the original damage count. Rechecking a separate hunt resolved one timestamp inversion and left 50 unattributed losses worth 212 HP unassigned.

Alder records the event identity at queueing, first draw submission and observed expiry when tracing is enabled. A receipt establishes delivery. Submission alone cannot establish that a player saw the number. The overlay still has no monster HP gauge.

The earlier guest log contained 17 temporary increases in native HP. Fifteen lasted one draw and the longest lasted 275 ms. The new monitors record the native hit callback and recovery after a pause. They never write HP. Five of 17 cases met the callback conditions with modeled status information. The remaining uncertainty is whether that information and the matching damage receipt are present together during a real reversal.

### Flight coverage

All 36 recorded scenarios for the approaches from Areas 4 and 2 into Area 1 retained the previous results. A closer look at the earlier Area 5 to 2 landing showed one pair of draws straddling a sharp height change. Their 3D separation was 10,156 units. The guest reached its first low position 34.9 ms after the owner, within 4.1 units of the owner's first low position. Report this timing separately from the distance after landing. The horizontal map alone misses the height change.

### Reproducing the checks

Run the portable tests in the [project instructions](../README.md). The [ground policy](../Tools/Expedition/alder_ground.h) and [conversion notes](../Tools/Expedition/CONVERSION.md) describe the limits. Each map needs its own measured floor and takeoff geometry.

For a local archive, run these from `Tools/Expedition` after setting `archive` to a directory containing Gunnar.txt, Lyra.txt, observations.csv, actions.csv and the original Clear.json. The logs and game files are private inputs. Each tool checks different evidence. A missing condition can cause an individual check to reject the archive.

~~~sh
python -B alder_damage.py "$archive/Gunnar.txt" "$archive/Lyra.txt" "$archive/Clear.json"
python -B alder_terminal.py "$archive/Clear.json" "$archive"
python -B alder_floor.py "$archive/Gunnar.txt" "$archive/Lyra.txt" "$archive/Clear.json"
python -B alder_submissions.py "$archive/Gunnar.txt" "$archive/Lyra.txt"
~~~

The first command requires a fully reconciled receipt archive. The next two investigate a one-point finish and a sustained one-HP interval independently of the original verdict. The last command requires Alder's label tracing and two closed logs. It works on a deliberately shortened combat test as well as a completed hunt.

## Larch monster synchronization

The paired module recognizes two Great Maccao flights that previously fell back to ground movement. The guest must first match the monster on the approach. A vertical step, a second forward rise and independent marker evidence establish the route. The module accepts positions from the current owner publication only. The same checks clear their state if ownership, quest, actor, destination or evidence changes.

| Recorded route | Earlier issue | Revised offline replay |
| --- | --- | --- |
| Area 4 to Area 1 | Guest repeated the old launch pose and 484 HP after both had reached 483. The first reading within one unit came 1.70 s after observed touchdown. | Accepted the second rise and first ground contact. Retired the single stale HP change in the replay that carried corrections forward. |
| Area 2 to Area 1 | The guest stayed at the gate through most of the ascent. Two long owner intervals occurred above the valley. | Checked the intervening publications, resumed on current evidence and accepted the first ground contact. No health correction. |

The [recorded flight tests](../Tools/Expedition/test_larch_flight.c) also cover a missed first rise and 70 negative cases across the two routes. The complete update loop was tested separately with simulated platform and actor access. The game logs omit some callbacks, packet arrival times and status fields. The replays cannot establish live rendering quality or zero drift.

### Two-hunter clear

Gunnar and Lyra cleared **Boot to the Head** in **20:36.28** on two local 30 FPS clients. Both showed the same clear time and returned to a hub listing both hunters. Both games exited normally. The test used separate saves with small-monster synchronization off. Neither Vulkan log recorded an error.

The live hunt used the **first Larch build**. The monster flew from Area 5 toward Area 2. Neither new approach to Area 1 occurred. The second Larch build adds the second route, retains evidence through a brief interruption on the first, and records ground movement after stalls. Its Area 1 results come from replaying prior hunts.

| Check | Observation |
| --- | --- |
| Damage | All 588 events reached Lyra in sequence. Both games went from 1,220 HP to zero. The host recorded no further positive HP or hits after the kill. |
| Attack overlap | Fourteen pairs of melee and remote damage reports occurred within 100 ms with recent input from both hunters. Two pairs fell in one host draw interval. The closest were 2 ms apart. These pairs can share a hit. |
| Attribution | The logs matched 521 melee events for 647 HP and 65 ranged reports for 570 HP. Events 195 and 537 account for the remaining 3 HP. Neither had an independently verified display and source. |
| Faints | Lyra rejoined the damage stream after 3.090 s and 2.883 s. She stayed at camp after the second faint. Gunnar delivered the final attacks in Area 4. |
| Flight | The first observed rises were 141 ms apart. The maximum sampled separation during the departure was 775 units. At the first touchdown sample the monsters were 13.16 units apart in 3D and 0.01 vertically, with 63 HP each. The first later pair within one unit came 1.367 s after touchdown. |
| Ground | Three of 5,079 closely timed polls exceeded 1,400 units in one Area 5 incident. Both clients showed 706 HP at the worst poll, with positions 2,006 units apart. |
| HP display | The guest's native HP reading briefly increased 17 times during the run. All returned to or below their previous value within 276 ms. Receipt totals cannot rule out brief visual discrepancies. |

### Remaining ground discrepancy

After a pause the guest briefly returned to several earlier positions on the same floor. Ordinary tracking had discarded the earlier history. A [separate offline test](../Tools/Expedition/test_larch_ground.c) recognizes two possible corrections when supplied with modeled intermediate movement and status agreement. The archived run does not establish that the host's separate status position agreed. The second possible correction assumes the original guest movement continued after the first. Neither decision runs in the installed module.

The next trace should record both status checks, the last nearby sample, the actual positions during the interruption and the first new agreement. The test must also cover a pause with a different actor or quest, a real ledge jump and a legitimate return along the same route. A correction should never move either monster to a historical position.

The main audit expects session messages produced by small-monster synchronization and therefore reports an incomplete session. A separate local network check verified the two opposite roles, the same network, all 8,719 paired observations, the complete damage stream, both returns to town and both connected states at exit. The result and hub screens were inspected separately. Remote play remains untested.

## Thicket two-hunter clear

Two local clients completed **Boot to the Head** in **19:57.76** on separate test saves at 30 FPS. Both windows stayed visible and both test profiles had small-monster synchronization off. Both clients showed the same time, took rewards and displayed both names in the hub. The host and guest still reported an active connection at shutdown. Both exited normally. No remote session was tested.

Gunnar used Dual Blades and Lyra used a Light Bowgun. The controller logs and owner timeline agree on seven melee and ranged report pairs within 100 ms of each other. The closest pair was 4 ms apart. Two pairs fell in the same host draw interval. Lyra fainted twice and resumed combat. The damage stream rejoined after 3.36 and 3.23 seconds. Lyra pulled back before the end.

| Owner record | Events | Damage |
| --- | ---: | ---: |
| Melee | 521 | 668 |
| Bowgun reports | 61 | 520 |
| Unassigned | 50 | 212 |
| Total received by guest | 632 | 1,400 |

Both clients reached zero. The last 7 HP are unassigned. The display trace lacks an independent match for one received melee event. These counts cannot prove a particular projectile, ammunition type or visible label for every hit.

The monster flew from Area 4 to Area 1. The guest returned to an earlier ground position and 484 HP after both actors had shown 483. The measured takeoffs were about 2.68 seconds apart. The guest remained airborne after the owner landed. The gap reached about 23,884 units in the flight trace. The first paired reading within one unit occurred 1.70 seconds later. Across the separate full-hunt sample, 29 of 2,491 positions paired within 10 ms were over 1,400 units apart. The 95th percentile was 61 units. The specific interrupted flight from Area 5 to Area 2 and the post-pause ground correction passed replay tests. Neither was exercised by this flight.

**Earlier trials and scope.** The first two trials disconnected with 209 and 645 HP remaining. In the second trial, Lyra's window spent about 156 seconds minimized. The restored HUD showed all 72 intervening hits for 247 damage after a faint. None of the 149 tightly timed position pairs during that interval exceeded 1,400 units. Severe drift still occurred later. The updated guest refuses to publish competing owner data after a role change. It can retain the damage recap for up to 12 seconds across a faint if the quest, actor, connection and fresh receipts agree. This does not change the game's networking timeouts.

Small-monster synchronization normally supplies the area-presence log used in earlier trials. With that feature off, the original check remains incomplete. Separate evidence matched the local network joins, role continuity over 8,663 valid observations, all guest receipts, both client states after returning to town and the results and player lists on both screens. This run cannot establish that disabling small-monster synchronization prevents disconnects. Normal profiles were left unchanged.

The three deliberate window interruptions across the first two trials recovered after restoring the guest. Neither client recorded a Vulkan error in the completed hunt. The earlier driver fault remains unexplained.

## Meadow two-hunter clear

Two local clients joined **Boot to the Head** at 30 FPS, travelled from camp through Areas 1, 2 and 4, then fought Great Maccao in Area 5. Both results showed **17:08.73**. Lyra fainted once, returned and resumed firing. Both hunters collected rewards and returned to the same hub. This run used ordinary controller inputs on separate test saves. It did not test remote play or inter-area flight.

The host recorded 392 melee hits for 483 damage and 99 guest reports for 857 damage. Together they account for all 1,340 HP. Ten guest report and blade hit pairs had matching guest receipts and arrived within 100 ms of each other on the host. The closest was 3 ms apart. Input traces also show overlapping attacks. The release log cannot independently identify the guest projectile collision or its ammunition type.

**Limits.** The guest HUD confirmed the first 325 of 491 numbered events. The windows stopped rendering while minimized, and 166 later receipts remain unverified. Both native HP readings reached zero. During combat the two readings sometimes diverged by as much as 111 HP. Of position samples matched within 50 ms, the share separated by over 1,400 world units rose from 4.36% before the first guest acquisition failure to 37.73% during the interruption. This timing does not establish causation. The clear does not establish frame-by-frame synchronization.

### Recognizing two Vulkan failures

The earlier queue submission failure (−4) followed an NVIDIA driver fault. The reason for that fault remains unknown. During this hunt an out-of-date swapchain (−1000001004) interrupted capture while simulation continued. Restoring the windows allowed both clients to rebuild their swapchains and draw the reward screens. Keep the test windows restored during capture. If this happens again, restore the affected window and check for a new swapchain and a fresh capture in the log. Treat a lost device separately and retain the system events and game log.

Use [the read-only log checker](../Tools/Expedition/check_vulkan_log.py) with one or more local log paths. Its optional `--require-clean` flag requires a logged swapchain, a normal exit and no recorded Vulkan failure in each log. For the meanings of the codes see the [Khronos Vulkan reference](https://docs.vulkan.org/refpages/latest/refpages/source/VkResult.html).

## Sylvan camera trial

Gunnar and Lyra joined the same local Boot to the Head hunt on two isolated clients at 30 FPS. Each hunter visited six fixed camera positions. The test placed the hunters at the selected positions, aimed with right-stick inputs and waited for both views to settle. The two clients used different positions at each shutter so the other hunter could not block the view.

Both clients logged the expected rendered distance at both Area 7 stops (183 units), Area 8’s left bank (310) and the drop toward Area 3 (185). The game already shortened the views at the Area 5 bank and Area 8’s right bank. Neither client logged an extra adjustment at those two positions. The [camera fixture](../Review/Expedition/Sylvan/Pair.json) records all 12 captures. Six native views intersected solid terrain in the static visibility check. All 12 were clear with the measured corrections applied.

This was a camera test. It ended after the camera checks, without completing the hunt or retesting combat, weapon aiming and monster synchronization.

## Earlier Fern hunt

Two local clients cleared **Boot to the Head in 25 min 12.76 s** using the Fern night stage and the Cairn release HUD. Both collected rewards and returned to the same local hub. The test used automated controls on separate disposable profiles. The bowgun hunter rejoined after the first faint and stayed at camp after the second. The dual blades hunter finished in Area 2.

| Check | Result |
| --- | --- |
| Travel | Six distinct trails covered. Both hunters took camp → 1 → 2 → 4 → 5, then 5 → 4 → 6. They traversed 2 ↔ 6 in opposite directions. All 11,630 paired observations placed both in one game room. |
| Flight | One Area 5 → 2 flight. All 60 airborne draws and the landing matched vertically at the recorded precision. The peak horizontal difference for matching updates was 3.44 game units. |
| Simultaneous attacks | The host logged a 2-point melee hit and an 11-point ranged report 61 ms apart. Both reached the guest. The logs cannot establish same-frame contact. |
| Damage | The guest received all 805 events. The 830 points attributed to hits and 570 points of unassigned health loss accounted for all 1,400 HP. |
| Finish | No additional hit was sent after zero HP. The release does not record whether the late-hit filter suppressed a callback. |

No natural ground recovery or mid-flight retry occurred. The run leaves those cases and other flight routes unverified. The Area 6 trail edge still contrasts with the clearing, some vegetation looks bright at night, and foreground equipment can block the camera.

The next useful test would keep the gunner in combat through the pond approach and the final hit. This report summarizes the original private run. Raw session logs, captures and saves are excluded.
