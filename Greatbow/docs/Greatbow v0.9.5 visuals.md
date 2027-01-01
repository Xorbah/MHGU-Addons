# Greatbow v0.9.5 visual review

This local build uses the `polish95` native profile and Greatbow Feedback built with `GB_GUILD_TRIALS=1`. The [v0.9.0 combat audit](Greatbow%20v0.9.0%20combat.md) remains the balance reference. The GitHub installer is unchanged.

## Reading the draw

The meter advances with elapsed simulation time. On a standard draw, the brass notch sits halfway along the bar. **EARLY** appears at 1.5 seconds when releasing R will fire an Emergency Release. Releasing before that point queues a full shot. **QUEUED** replaces the early-release prompt once the shot is committed.

Two jade chevrons mark passive armor during the last second of the pull. The shield tracks Defensive Brace independently. Armor still allows damage. The gold diamond marks full charge at three seconds. Faster weapons and landing follow-ups use their own timelines, so the order of the chevrons and the early-release cue can change.

## What changed in motion

* The string returns to the line between the limb tips on launch. The hand and grip ease out over five simulation ticks, about 0.17 seconds. The bow follows lateral travel during that transition while dirt stays at the firing point.
* The grounded carry pose uses the hunter's hand height and weapon scale to angle the lower limb above the plane of the boots. A full plant retains the original 45-degree angle. This correction does not sample terrain under the entire moving bow.
* A missing hand transform no longer consumes the pending grip reset after an interruption.

## Verification

All 273 project tests and 111 native checks passed. The 109 checks from the previous build still pass. Both memory layouts reproduced the same 24 recorded contact cases each, including effective power. The new render checks cover shell timing, a moving hand, an interrupted reset, carry height and airborne exclusion. The feedback fixtures cover every tick of the standard, accelerated and landing timelines, including the evolved fast bow, queued shots, exhausted stamina and knockout. The default feedback build also passed its fixtures.

The live check used an isolated Guild hunter with a level 3 Greatbow in quest 807 at 60 fps. The controller unsheathed, turned, then held R for 112, 202, 186 and 64 frames. At each confirmed launch the controller held a lateral input for 36 frames, alternating left and right. The test sampled the hunter origin, the support point and the rendered lower tip. The tip is computed from the bow root transform at local coordinates (0, −108.38641, 8).

Across 2,150 samples the hunter had zero measured translation during the plant and draw. The tip stayed within 0.001 game units of the planted point through launch. The original carry pose put the tip about 68 units below the boot plane at idle. The revised pose measured 5.39–5.40 units above it. All four recoveries stayed on or above that plane within 0.001 units, including the brief 16:12 transition. Near the camp wall, the camera moved close enough to obscure some of the weapon.

| Shot | Direction | Motion value | Net recovery travel |
| --- | --- | ---: | ---: |
| Emergency Release | Left | 95 | 348.76 |
| Full | Right | 190 | 384.00 |
| Precision | Left | 195 | 356.69 |
| Queued full | Right | 190 | 384.00 |

Travel is measured from the actual hunter position. Obstacles can shorten a strafe. A queued shot fires automatically and can skip the visible full-charge hold.

This was a base-camp animation test on level ground. The controller did not fight the monster or measure clear times. Slopes, multiplayer playback and every combination of model and Hunter Style have not been visually reviewed in this build.

[Recorded measurements and build hashes](Greatbow%20v0.9.5%20visuals.json)
