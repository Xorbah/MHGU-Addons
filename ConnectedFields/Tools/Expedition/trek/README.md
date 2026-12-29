# Jurassic Frontier ground-route reproduction

These offline checks cover the Area 5–4–2–1 spine in both directions. They use the regenerated approach tables and a 200-unit steering lookahead. Keep this directory at `Tools/Expedition/trek`, beside the parent directory's `trek_route.h`, `travel_floor_v2.h` and `travel_join.h`. Use `--expedition` or `TREK_EXPEDITION` to select another header directory. All output goes to a separate folder.

## Run

Python 3.10+ and a C11 compiler suffice for the baked approach tests. Use `--cc zig` for Zig or `--cc` with a compiler executable path. From this directory run

```sh
python -B run.py --joins-only --output /tmp/trek-check
```

The terrain replay also requires NumPy, an existing local copy of the converted Ground Travel collision archive at `romfs/nativeNX/loc/arc/stage/map_com/m01.arc`, and the local converter directory containing `arcpack.py` and `sbc.py`. Set `TREK_COLLISION` and `TREK_TOOLS` or pass `--collision` and `--tools`. The archive digest is pinned in `travel_floor.py`. No game launch, installed-file edit or network connection is needed.

```sh
python -B run.py --rebuild --output /tmp/trek-rebuild
```

The rebuild reads matching ground, wall and shell records. It compares both generated data headers with the parent copies after newline normalization. Omit `--rebuild` to replay the checked-in headers directly. Extracted collision arrays and compiled tests stay in a temporary directory. Keep the rebuilt headers, `report.json` and `replay.csv` in the chosen output folder. The three route centerlines in `frontier_paths.json` are the project's registered trail controls. The small fixture in `trek_inputs.h` contains numeric poses and stride lengths only.

## Interpreting the report

- Each point holds world X/Y/Z, cumulative 3D distance, sampled half-width and outgoing signed grade. The line test clips segments against floor triangles within 10 vertical units. Width is a finite set of lateral probes and a swept wall check. It does not certify every possible actor footprint.
- The join test exercises every linked cell center using 22-unit steering increments. Missing ground, disconnected shelves, obstructions and unmatched floor heights can reject an approach. A join station is a target for continuous movement.
- Each angular limit tests all 12 directed station pairs at 20, 35, 52 and 65 horizontal units per tick. The separate approach set contains 13 captured starts, four older position examples with assumed yaw, and one repeat of frame 12670 using its first 40 recorded XZ stride lengths. That gives 72 trials per steering mode. The last two captured starts are combat-position probes. Frames -1 to -4 denote older examples. Frames -100 to -107 identify the separate reverse set below.
- Mode 0 uses the supplied yaw. Mode 5 starts aligned to the first waypoint and applies full displacement. Mode 6 also scales displacement by the nonnegative cosine of the pre-turn error. The report tests raw caps of 0x480 and 0x580 plus the 2.4× variants and a 0x400×2.4 reference. One revolution is 65,536 units. The measured strides include a 141-unit step. Reusing that sequence with a new steering direction models timing only.
- Ground is sampled every 12 horizontal units or less. The upper model accepts a higher rim up to 24 units above the previous support. The nearest model follows the closest height instead. The two can disagree where trail and room floors overlap, especially at the 4→2 entrance. The replay tests three wall rays at actor center, with no animation, body sweep, avoidance, network timing or native physics. Arrival, refused starts and failures after admission are counted separately. Live actor traversal still needs its own verification.

## Measured Area 5 departure

The 5→1 regression starts at frame 39030, immediately before the travel request, at (30608.57, 745.09, −17794.92) with heading 55227. V3 declined this start. V4 refits the quantized gradients of only cells 2181 and 2289 on a diagonal change of slope. It checks the original 9- and 25-unit inner and outer residual limits and the same floor, wall and neighbor checks. No existing pointer or runtime limit is changed.

The separate `departure_5_to_1` report covers each speed with and without the earlier 40-step stress prefix. These eight trials per steering mode are additional to the 72-case sample above. The aligned 2.4× tests at 0x480 and 0x580 must reach the Area 1 station in the upper-rim model. The station is about 210 horizontal units from the original combat target. The replay does not simulate a final combat approach or prove the live actor will select that support layer.

## V5 approach and reverse coverage

V5 keeps the V4 slope repair and the same centerline. Four small Area 5 entry rectangles in `edge_cells.py` cover the valid shoulder beside a wall and the turn onto the first bend. For each one the generator checks the center's 160-unit wall clearance, fits a local floor plane and tests 81 paths for grade, continuous ground and 90-unit swept wall clearance. The maximum sampled floor-fit error in these four rectangles is below 0.334 units. The runtime retains the 18-unit height check, 213-unit waypoint range and the existing station projection limits. It declines unsupported approaches.

The V5 Area 1 grid spans X from -4500 to 5900 and Z from -4100 to 5800, with 7,331 supported linked cells. This includes the Area 1 side of the camp entrance. The route does not enter camp. The V5 grids together have 19,572 linked centers. The 22-unit center sweep is separate from the yaw-limited terrain replay.

The extra `reverse_1_to_5` checks use eight Area 1 poses, including the two negative-X landing observations, the off-line goal near (2721, -339, -1105), the normal station and three camp-side probes. Each uses mode 5 at all four speeds with and without the recorded prefix. The resulting 64 trials model an initial stationary turn toward the first waypoint. They test travel back to the Area 5 station and omit any final combat approach. These V5 checks contribute 352 rows per combination of turn cap and support model.

With a planted initial turn, 0x580 scaled by 2.4, the upper-floor model and full displacement, the replay requires all 72 original approach trials, eight measured Area 5 departure trials and 64 reverse trials to reach their stations. Results with other turn caps, floor choices or starting yaw are sensitivity checks. The simulated motion loop allows 4,500 updates. The `over_2200_updates` count identifies successful runs exceeding the earlier 2,200-update limit for comparison. The current controller allows 3,300. The long end-to-end runs at 20 units per update can exceed 2,200. This timing measure excludes action setup, stationary turns, handoff and any delays between native updates.

## V7 eastern Area 1 coverage

The V6 Area 1 grid extends the eastern limit from X = 5,900 to 6,900. It preserves the previous Z range and the original road stations. The new grid has 7,514 linked centers, bringing the total to 19,755. V7 retains the V6 partial cell beside the wall at (4900, 3600) and adds a second at (5400, 3600). Both strips span Z from 3622 up to 3650, with X from 4850 up to 4950 for the first and 5350 up to 5450 for the second. The upper bounds are excluded. All 81 samples per strip are checked for at least 160 units of wall clearance, in addition to the same fit, grade, sweep and support checks as the Area 5 entries. The two broad wall cells remain blocked.

The Oak fixture records the first occurrence of each of 29 distinct Area 1 request poses among 103 requests, ending at frame 27663. The test asks whether a planted, aligned return to Area 5 would be physically supported from each start. The original AI often requested travel within Area 1. These checks do not imply that it requested or executed the full return in that hunt.

The `oak_1_to_5` and `oak_by_frame` groups add eight trials per pose, at the four speeds with and without the earlier measured prefix. Those tests bring the V7 sample to 584 rows per combination of cap and support model. At the nominal 0x580 scaled by 2.4 and using the upper support model, every Oak run must reach the station within 3,300 movement updates. The report includes `over_3300_updates` separately. Trial-specific runtime hooks, including the delayed-stride recovery, are outside the movement simulation.

## V8 shelf regressions

The first Sage return request at frame 16961 started on one floor. At frame 16966 the old diagonal steering entered the area of overlapping floors near (4373, 3472). Native movement selected the lower one, about 70 units below the expected surface. The Area 1 table now directs two cells west along Z = 3500 before turning toward the approach to station 137. The lower pose remains ineligible. The generator tests both replacement segments for grade, continuous support, wall clearance and competing floor heights.

The 28 `sage_1_to_5` runs cover the original start, the last position before the drop and the later successful departure. Each starts aligned and repeats all four speeds with and without the earlier stress prefix. The original start also uses its five measured XZ stride lengths before continuing at each speed. Before joining the route, the test probes Area 1 ground at most four units apart and records a failure if a path crosses the eastern shelf with more than 40 units of vertical separation. These probes are separate from the runtime's own height and progress checks.

The Area 5 test uses the same steering function as the module. It checks the bend in both directions from the Sage samples at frames 22150 and 22345. In `replay.csv`, tape 3 uses the recorded horizontal stride lengths and newly calculated headings. A zero in the speed column on those rows means variable speed. The longer line can require up to six additional modeled steps of 34.5 horizontal units after the record ends. The `extra_steps` column counts them. Tape 4 uses the four fixed speeds. Inbound runs end at the Area 5 station. Outbound runs end once they clear the bend at station 1420. A passing outbound bend check does not establish arrival in Area 1.

The `sage_bend` summary compares the largest absolute change in Y between native samples with the replayed change. It also checks the vertical separation between packed floor layers along the actor center in the Area 5 overlap, X from 32200 to 32650 and Z from -12800 to -12100. At the nominal scaled 0x580 cap, both floor models must pass all ten local bend tests, stay within 20 units of layer separation there, and keep the largest vertical step in the measured-prefix runs within 25 units. The raw caps and the other scaled caps are sensitivity checks. This adds ten rows to the 28 new Area 1 trials and the 584 older trials, for 622 rows per configuration and seven configurations. Forward nearest-floor runs can still fail at the separate Area 4 to 2 overlap. Live evidence is needed to check which surface native movement selects.

## Live movement checks

A retained journey belongs to one actor, quest and identity. In the merged room, a same-clearing patrol can return to 5 after a completed 5→1 trip. The same actor can retry a real migration after an interruption and combat in 1. A transient restart in 2 or 4 preserves the original departure. The game still selects the next action and may choose combat. An unsupported migration starts a planted turn so the high arc is never used as a fallback for a failed ground route on this quest.

One instrumented run reached (1688.53, −358.63, 2444.64) with the actor still running. The station model was 20 units above it. A packed-floor sweep identified two coincident surfaces there. The extra support check is limited to stations 45630–46390, a lateral error of at most 6, an upper floor within 0.10 of −338.628 and an actor elevation within 2.10 of −358.628. The trace keeps the signed error. The controller never writes an elevation.

### Stalled frames

The controller can keep steering on a supported straight section during a delayed native stride. It needs consecutive owner frames, the same actor and the same run serial. Every 160–210 unit stride is checked against thirteen points on the mapped road. For a start offset above 6 and through 8, the end must return within 2 units and the motion must agree with the prior aim to within 0.25 units. Longer strides through 288 units require twenty-one probes and recent timing evidence.

- The usual delayed case follows a 180–500 ms interval two updates earlier. Distance has to agree within 18 units with the measured 1,050 units per second, capped at eight ordinary updates. A sloped stride can use its three-dimensional distance if the actual direction matches the previous aim.
- A delay over 500 ms and through 600 ms only qualifies for a capped step of at least 262 units starting within 4 units of center, with the same direction check.
- After a verified capped stride following a 365–500 ms delay, the game can apply the remaining distance in the next update. Check both lengths against elapsed time, with a second interval of 12–110 ms. Any unused distance expires on that update. A new action, replan, missing frame or invalid timing clears that allowance.

The Sage recording includes a 276.61-unit step after a 413 ms pause. The Aloe fixture in `aloe_steps.h` adds the two-step catch-up and measured refusals on bends. The route audit still flags every raw step over 160. No missed poses are inserted. A steering check cannot establish what was visible between rendered frames.

The [Tetsucabra check](TETSU_32.md) uses quest 303 traces separately. Its reference geometry is excluded from the playable module.

## Rebuild and audit the multiplayer preview

From the ConnectedFields checkout, use the same compiler and Vulkan header settings as the sync build. The extra variant writes to `build/trek` and leaves `build/sync` alone.

```sh
bash module/build.sh trek
cc -std=c11 -O2 -Wall -Wextra -Werror Tools/Expedition/test_trek.c -lm -o /tmp/trek-test
/tmp/trek-test
cc -std=c11 -O2 -Wall -Wextra -Werror Tools/Expedition/test_escape.c -lm -o /tmp/trek-escape
/tmp/trek-escape
python3 -B Tools/Expedition/trek/test_audit.py
python3 -B Tools/Expedition/trek/test_critical.py
python3 -B Tools/Expedition/trek/audit.py host/log.txt guest/log.txt --actions host/actions.csv
```

The standalone module uses the original game installation's locally generated texture stream and matching connected night stage. The two Windows preview launchers check the exact tested build in `trek19-paired-sync`. They require an existing, configured local test installation. A fresh compilation can have a different binary hash. Both seats use private page v8, which carries the original start of each run and its age. Close both older preview clients before launch.

For an instrumented pair, the audit consumes the owner and guest HUD trace logs and the paired action sampler CSV. The ordinary play launchers disable traces. The audit reads native positions separately from minimap coordinates. It treats a missing frame, a changed actor or action, a large step, a premature guest idle or a missing terminal arrival as an incomplete result. Review the distinct native handoff case independently. The trial covers Great Maccao in the local two-hunter 10106 quest on the connected Area 5–4–2–1 corridor.


## Reading the native guest trace

The input sampler and the native trace are independent. The sampler checks the guest action at intervals. The direct trace links each guest steering call to the host action serial and both local-page ticks in the same epoch. A draw can observe the steering publication or its immediate successor. The audit reports the latter count separately. It requires consecutive guest frames, ordered publications, at least twelve callbacks and an endpoint difference of at most six host frames. It never fills a missing frame. The command returns a failure if any travel attempt is incomplete, including an expected hunter interception. Inspect the per-attempt records. When both types of guest evidence are present, either can establish the native run. A sampling gap stays visible in the report.

## Critical migration evidence for quest 10106

The audit uses Python 3.10 or newer with the standard library. It only reads local captures. Use a closed snapshot when possible. A partial capture can end before the guest receives the last event.

    python -B verify_critical.py path/to/aloe-pair --output path/to/summary.json
    python -B verify_critical.py path/to/Live
    python -B test_critical.py -v

The pair layout uses folders ending in 0 and 1, for example aloe0/log.txt and aloe1/log.txt. The owner folder holds actions.csv, observations.csv and Return*.csv or First*.csv. The alternate archive layout uses Gunnar.txt and Lyra.txt and the two sample files at the root, with the combat CSVs there or in Gunnar/. Use --prefix to select a pair name or --controls to give explicit combat CSVs. Use one hunt per pair.

## What qualifies

A low-health departure needs a live 10106 two-hunter session, a single identified monster, a positive owner HP at or below one fifth of its measured maximum, and an owner state reading for the exact request frame, identity and HP. Both hunters and both views of the monster must be alive in a nearby field sample. This is the trial's low-health band. It does not establish a game-programmed threshold or the reason for an AI decision. The 25%, 20% and 10% readings report the first observed samples. A paired opening estimate can provide context for older files. It cannot qualify a departure without native maximum evidence.

Only an owner AI request 100 with the expected 0x16ff05 flag bits, a unique matching selected run, and a matching 2/0 start between different regions qualifies. Request 61 is patrol. Same-region requests, retries and declined selections are listed separately from matched starts in request_100_counts. A selected destination can differ from the AI's logical destination in the merged field. A visible 2/60 turn by itself does not establish a move.

The separately sampled bit at actor +0x1408 bit 10 can bypass a native selection test. The checker declines an observed override at request time. An earlier consumed override cannot be ruled out. No label in this report asserts the monster fled because a particular hunter hit it.

An arrival additionally requires continuous same-action owner progress to its route endpoint, native guest steering and matching publications, sampled actions and both clients' positions. A native guest step or matched-publication error above 160 rejects verification. The CSVs may span asynchronous reads. Their maximum gap remains informational.

## Transport epochs and attack evidence

The whole-recording result in paired_arrivals requires one positive shared epoch across all draws. The context reports the first and last draw in every transport span, including guest startup with no binding. A receipt restart is a change of transport identity, even if the hunt, actor and publication counter continue.

The independent bounded_single_epoch_arrivals count and each migration's bounded_epoch describe a specific run covered by one contiguous nonzero shared epoch on both seats. This narrower result does not repair whole-hunt continuity. Do not add the counts. The bounded pre-request pressure summary requires coverage of the full preceding five seconds as well.

Input windows join declared host X/A or guest A commands to unique scheduled acknowledgments and consecutive seat-local draws. Guest X reloads and evasions never count. Damage evidence requires paired owner and guest labels for the exact epoch and sequence, corresponding wire events, positive matching amounts and bounded receipt timing. An accepted remote report alone cannot identify projectile subtype. Neutral losses never identify an attacker. A uniquely matched single neutral recap and resume can explain an accounting gap only in aggregate_only_neutral. It never increases the individually paired count.

Compare hits in the five seconds before the request, after first observed low health up to the request, and during travel. A control hold or previously accepted hits do not show that both players kept attacking during travel.

## Why the legacy field is diagnostic only

The old raw log token named `weak` supplies ground_record_bit13. Its domain-specific meaning is unknown. Its value, including either 0 or 1 and a same-frame transition, has no effect on the health or migration result.

The following local cross-checks use main-relative offsets for the inspected build.

* At +0x81fa0, the getter extracts bit 5 of byte actor+0x1069, equivalent to bit 13 in the little-endian word at actor+0x1068.
* At +0x97c4c through +0x97c58, the target query reads that word for an actor. The fallback at +0x97c5c copies the ground-hit record from actor+0x1060 to stack+0x20. It runs the ground query at +0x97cd4 through +0x49ba8 and +0x18192c. At +0x97cd8 it reads the corresponding word at stack+0x28.
* Local Definitive Edition notes in monsters/dalamadur/module/dala_ai.c lines 10–17 identify the actor ground record and the floor-class lookup. The ground-query signature in monsters/dalamadur/module/dala_walk.c lines 297–306 independently identifies the hit record at +0x1060 and the separate polygon attributes at +0x10a0.
* The test at +0xb6fa4 and group-12 branch at +0x82efc explain why this field was investigated. Neither establishes a physiological or damage threshold. No inference is made about which individual packed surface attribute produces the bit.

## Rebuild the Area 2 shoulder

The Ground Travel preview pairs `trek17-field-sync` with `trek19-paired-sync`. Use the same prepared Cedar sync stage as the regular Sync Trial for input. Keep that original stage. Its five files and the matching converter tools are local dependencies. The scripts read game assets locally, and no game archives belong in the repository.

Set `CEDAR` to the original `cedar-field-sync` directory containing `mods`. Set `STAGE13`, `STAGE15`, `STAGE16` and `STAGE` to four separate unused directories and `TREK_TOOLS` to the converter directory with `arcpack.py`, `sbc.py` and `mod.py`. Run from this directory with Python, NumPy and a C11 compiler.

```sh
python -B test_build_stage.py
python -B build_stage.py --source "$CEDAR" --output "$STAGE13" --tools "$TREK_TOOLS"
python -B build_stage.py --source "$CEDAR" --output "$STAGE13" --tools "$TREK_TOOLS" --verify-only
python -B test_build_rim.py
python -B build_rim.py --source "$STAGE13" --output "$STAGE15" --tools "$TREK_TOOLS"
python -B build_rim.py --source "$STAGE13" --output "$STAGE15" --tools "$TREK_TOOLS" --verify-only
python -B build_rim.py --wedge --source "$STAGE15" --output "$STAGE16" --tools "$TREK_TOOLS"
python -B build_rim.py --wedge --source "$STAGE15" --output "$STAGE16" --tools "$TREK_TOOLS" --verify-only
python -B build_rim.py --bank --source "$STAGE16" --output "$STAGE" --tools "$TREK_TOOLS"
python -B build_rim.py --bank --source "$STAGE16" --output "$STAGE" --tools "$TREK_TOOLS" --verify-only
python -B test_peer_trace.py
python -B test_stride_audit.py
export TREK_COLLISION="$STAGE/mods/Connected Frontier/romfs/nativeNX/loc/arc/stage/map_com/m01.arc"
python -B run.py --rebuild --output /tmp/trek17-check
```

The builder verifies the exact source set, packs the shared floor and projectile shell, and uses the same shoulder triangles for the visible terrain. It preserves all three quests. Verification includes reading the packed bytes back. The two ground routes and both sets of Area 2 approach heights must match that new collision archive. The original Cedar collision is still recognized for baseline comparisons. Use the newly generated stage for the header comparison.

The second builder reshapes two faces on the steep west side of the shoulder and seats the two raised corners of a nearby rock. Its ten walking triangles agree across the packed collision, projectile shell and visible cover. It keeps both heights where two overlapping native floors have independently supported actors. Rebuild the movement tables from the final archive. The change affects 18 entries across the two Area 2 approaches. Both bank departures remain connected. The Trek 16 scenery pass splits the visible cover and fern overlays along a native crease. It reuses the Trek 15 collision byte for byte. The historic 5.59-unit art gap on this crease falls below 0.001 units. The separate native taper remains.

The last pass reshapes the interior of the west bank. Ground, projectile shell and the visible surface use the same fourteen walking triangles. Of these, faces 6, 7 and 10 have only one support in the tested approach strip. The controller checks the exact triangle boundaries, consecutive action and serial, forward approach, height and ground proximity before correcting the vertical coordinate. It leaves the airborne poses alone. Keep the packed geometry and the planes in `trek_bank_support` in sync.

A long guest update can advance the monster even when the last host publication has already been consumed. Before the normal blend, `trek_guard_stride` checks the local run, target, recent owner identity and two collision poses. Only a continuous, forward 156–210 unit movement along supported ground can be shortened to its first 156 units. The subsequent blend still shares that budget. The audit checks the final draw independently and still flags motion above 160 units. See `test_swept_steps` and `test_bank_attack` in `test_trek.c`.

Controller 18 follows the same stage 17 route. The older `[trek-start]` correction requires prior native run evidence. A later reset can arrive while the guest is still switching from idle to running. In `test_late_origin` the guest had already advanced 1,235.10 units when it returned to the owner's original start. The action was sampled on either side of the event. The test exercises the inferred transition and 28 refusal cases. The 156-unit result is a replay of one step.

To check this variant in a paired capture, align `[trek-lag-arm]` and `[trek-lag-check]` with the owner tick and local action serial. Only `[trek-lag]` records a committed correction. It requires two consecutive accepted positions on the same run, fresh matching health and identity, a reset within four units of the original start and an ordinary follow step that passes on a trial copy. Check all subsequent draw intervals separately. A bridged interval, lost publication, oversize step or canceled action still counts against continuity.

Controller 19 adds two cases. In `test_first_stride`, the first steering hint follows an actual guest draw at the original start. It has no preceding steering hint. The controller requires the preceding native pose, the current pre-motion pose and the original run start to agree before it shortens an accepted blend. A `[trek-first]` entry records the result. The trial uses an inferred pre-blend position because only the previous and final draws were recorded.

In `test_bridge_rise`, a guest already in a sustained long-range recovery has an eastbound grounded attack on the Area 2 bank. The correction follows the seven single-support triangles from the measured approach. It shortens the proposed step to keep both the native displacement and the displacement from the prior visible position below 160 units. It does not extend onto the next native slope. An additional step there can change when the guest returns to ordinary following. Recheck the floor from the packed collision file and match each `[trek-rise]` to consecutive actor positions. A marker can retain its old publication number during a valid recovery.

For both corrections, `stride_audit.py` compares the logged result with the final client draw. A passing single step establishes only that interval. Always inspect the complete run and any interruption with `audit.py`.

The owner can retain steering across an eight-stride delay on the 5 to 4 leg with measured timing from eight recent movements and a supported sweep. This does not change the observed displacement or the continuity thresholds. The `mallow_steps.h` fixture exercises the original sequence and 28 refusals.

The guest records the final pose of a matched running frame. During the next frame it counts the native step toward a 156-unit budget and can shorten only the ordinary synchronization correction, along its original segment. A stale, mismatched or interrupted run invalidates the comparison. This leaves the 160-unit audit limit unchanged. The C replay covers the 175.44-unit Iris step and refusals. A native warp or a missing observation can still fail the audit.

The v8 handoff also checks for the specific delayed 0x1402 to 0x0002 transition in the Lilac opening. On two consecutive strongly corroborated ground samples, a fresh run can restart at the exact old origin while the guest was already following it. The ordinary position commit can then use the current accepted owner sample if it is within one stride of the last committed guest pose. It cannot initiate a run, alter HP, change collision or rescue a rejected sample. See the replay and refusal cases in `test_trek.c`.

New peer traces include the owner serial and epoch alongside the local action counter. Old captures still require equal serials. Both audit tools count missing steering requests and missing draws separately. A matching hint at a native steering call does not prove the game consumed the target. Use adjacent positions as independent evidence. Run `python -B stride_audit.py Lyra.txt` to compare individual correction records with adjacent guest draws. Whole-run checks include movements where no correction was logged.

### Reproduce the original pursuit

A previous chase crossed X 10,882 and Z 2,926 along the south side of the 1–2 link. The monster climbed 41.32 units in one update. This happened while the game controlled the chase. Use the original Cedar files for both historical diagnostic tools below.

```sh
BASE="$CEDAR/mods/Connected Frontier/romfs/nativeNX"
python -B chase_floor.py --collision "$BASE/loc/arc/stage/map_com/m01.arc" --tools "$TREK_TOOLS"
python -B chase_scene.py --collision "$BASE/loc/arc/stage/map_com/m01.arc" --scenery "$BASE/arc/stage/m01n/a01.arc" --tools "$TREK_TOOLS"
```

On the new packed ground the recorded rise is 4.29 units. The 161 samples across the observed step each have one support. Scenery differs from that floor by at most 0.336 units along the recorded line. Before the final visual pass, the adjoining wedge differed by up to 5.60 units. The old bank retains an 8.88-unit lip at the taper. The 1,251 center and offset control points kept their original heights. Keep these checks separate from live actor measurements, camera coverage and in-game projectile tests.

## Area 2 bank departures and delayed frames

The two-hunter Iris hunt had fourteen declined escape requests at (11272.79, 101.52, 1982.11). Both directions had two unlinked cells near that distinct bank. The refit in `iris_departure.py` fits each local slope to the packed terrain and connects east toward (11400, 85.25, 2000) before turning onto the shared trail. It keeps the 9 and 25 unit fitting limits, wall checks and 18-unit actor height limit. The 883 sampled approaches include the actual request. The tests check both neighboring cells, blocked heights and completion of the approach from the original feet.

The controller still drops its steering hint when the native displacement cannot be verified. If the same patrol restarts within 12 frames and loses continuity again within 12 frames of that restart, it can take a normal planted turn for up to 12 frames from the second cancellation. More requests cannot extend that interval. The first retry, different actors, new destinations and escape requests remain eligible immediately. This changes the request selection only. The game controls the movement.

## Match live actors to the repaired terrain

For Trek 17 supply the Trek 16 collision input, both completed logs and the matching 28-column observations. Use a fresh output directory. For Trek 15 and 16 use `--rim` and its Trek 13 input. For Trek 13 use the original Cedar input with neither option.

```sh
python -B shoulder_audit.py --bank --tools "$TREK_TOOLS" --collision "$STAGE16/mods/Connected Frontier/romfs/nativeNX/loc/arc/stage/map_com/m01.arc" --host Gunnar.txt --guest Lyra.txt --observations observations.csv --output /tmp/shoulder-audit
```

The CSV includes positions directly above or below a repaired triangle. Monster rows use native coordinates. Marker rows independently track the displayed map marker. The output includes repeated stationary readings and attack poses. Review the actual action and surrounding frames before attributing a height difference to the ground. This check does not interpolate missing observations.
