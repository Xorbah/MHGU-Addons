# Jurassic Frontier · Thicket

The western entrance to Area 6 keeps the trail geometry and the native grass added in Meadow. The [new grass pass](../Tools/Expedition/thicket_turf.py) adjusts how the model stores texture coordinates and samples nearby parts of the same grass twice in one draw. This adds 3,410 triangles and 70,408 model bytes. The walking and projectile floors, cameras, quests and other rooms are unchanged.

Across nine comparable night walking views, the median reduction in fine grain on the grass shoulders was about 23%. The close view still shows a faint pattern. These measurements cover individual frames. They do not measure flicker over time. The [build record](../Review/Expedition/Thicket/Installed.json) covers day, night and local Sync.

## Meadow baseline

The western approach to Area 6 now carries the clearing’s grass over the end of the trail. One translucent draw uses the local grass texture, follows the surface and fades out across the shoulders. The extra leaf layers recede along the same irregular outline, including the pocket near the left shrubs. A fine speckle is still visible at close range.

The [Meadow builder](../Tools/Expedition/meadow_trails.py) accepts the final Sylvan stages. It changes the Area 1 and 6 visual models and preserves the quests, collision archive and camera module. Each lighting variant adds 1,797 vertices and 3,410 triangles to the grass draw. The [three packed checks](../Review/Expedition/Meadow/Installed.json) rerun the floor and camera measurements below.

[Two-hunter hunt and rendering checks](playtest.md) · [Trail blending guide](../Tools/Expedition/CONVERSION.md)

## Sylvan terrain and camera baseline

The western trail from Area 1 to Area 6 now rises smoothly into the clearing. The field uses the same grade for the visible trail, the walking floor and the projectile floor. A small triangle closes a gap at the end of the collision mesh. Meadow and leaf materials cover two pockets where darker moss showed through.

The three scenery builds reshape overlapping rock layers in Areas 1, 8 and 9. Extending the lower edge of the sky dome closes distant gaps seen above Areas 6 and 7. The camera code is unchanged from Verdant. The [paired playtest](playtest.md) checks the actual render logs for both hunters.

| Packed check per build | Result |
| --- | --- |
| Western entrance | 32,544 floor samples. Missing points dropped from 46 to zero. The largest forward change across four world units fell from 97.43 to 1.46. |
| Terminal gap | 20,433 additional samples covered. Both floor records agree. The other 526 compressed records are unchanged. |
| Area 6 views | 865,152 sampled rays across three approaches reached solid ground. The new western view uses the higher hunter position and follows rays out to 4,500 units. |
| Sky coverage | 3,240 sampled headings across three locations and three pitches reached the sky. |
| Camera | 45,774 ordinary views unchanged. Of 15,258 low views, 140 moved closer and the number with a solid obstruction fell from 13 to zero. |

See the [build manifest](../Review/Expedition/Sylvan/Installed.json), [west crossing](../Review/Expedition/Sylvan/Walk.json) and [two-player camera results](../Review/Expedition/Sylvan/Pair.json). From the field tools folder run `python -B verify_sylvan_package.py` and `python -B verify_sylvan_pair.py --stage <local-sync-folder> --replay ../../Review/Expedition/Sylvan/Pair.json`. The second command replays the original measurements against the packed field. It does not start another game. Follow the [build notes](../README.md) for local dependencies.

Some distant walls and side slopes remain faceted. Plants and transparent layers can still cross a view. These measurements cover specific paths and camera angles.

## Previous Verdant build

## Terrain and camera

Three approaches into Area 6 now have continuous opaque ground. At the Area 1 entrance the bank closes the opening beneath the clearing. From Areas 2 and 4, the material on the upper lip continues down into the moss beside the trail. Each piece inherits the original material, texture coordinates, normals and lighting at its upper boundary. It widens only where the trail leaves enough room. A real change in floor height still reads as a step, particularly on the western entrance.

The far ridge behind Area 6 now descends behind the nearer rocks. The Area 3, 7 and 8 passes remove isolated overhangs and matching translucent fragments. The distant outline visible from Area 8 still has angular rock silhouettes. Some belong to overlapping Area 9 scenery.

The field module shortens the rendered camera distance when a low angle would put terrain between the hunter and the lens. It checks the local hunter, view direction, elevation and distance around the 5–8, 7–8, 8–9 and 10–3 approaches, plus unusually long camera distances near camp. The adjustment fades out as the camera turns or moves away. A shorter distance selected by the game takes precedence. At the tightest turns the view can come in close to the hunter’s shoulders.

Only depth translation changes in the returned view matrix. Aim direction, field of view, the game’s stored lens and the walking surface stay unchanged. Damage indicators use the same adjusted matrix as the scene. The normal Circular HUD launch and other maps keep their existing modules.

## What was checked

Packed scenery changed in Areas 1, 3, 6, 7 and 8. The walkable trail vertices and indices, collision archive, quests and texture streams match the previous build. The day, night and Sync stages use separate verified field modules.

| Check per build | Result |
| --- | --- |
| Three Area 6 approach bands, 4 × 4 samples per pixel | 865,152 rays reached nearby solid terrain. No uncovered rays. |
| Opaque Area 6 additions | 1,116 faces. No positive-area overlap with the trail. |
| Ordinary follow and turning views | 45,774 unchanged by the camera adjustment. No solid obstructions. |
| Level-angle views | 140 of 15,258 moved closer. Solid center obstructions fell from 12 to 0 and near-plane contacts from 3 to 0. |
| Extended camp checks | Three floor contacts before adjustment, none afterwards in 172 synthetic views. |
| Recorded camera replay | All 26 earlier measured views clear on each packed stage. |

The starting values in the level-angle and camp rows use the updated scenery before camera response. The previous Canopy stage had 28 level-angle center hits and 16 near-plane hits. Every count is specific to the tested poses. The geometry checks distinguish front-facing opaque surfaces from transparent plants and backfaces. They do not predict every animation, mid-turn view or moving monster.

In solo tests, the game left four nearly level views obstructed with its ordinary 490-unit camera. The final rendered distances were 183 units at the two Area 7 positions, 310 by the Area 8 hillside and 185 at the 10–3 drop. The game already shortened two other views on its own. The daylight runs verify settled hunter positions and original images. Only the night and Sync clients supplied independently measured lens vectors. The Sync check was solo. This pass did not repeat a paired hunt or validate every weapon’s aiming mode.

## Verification files

The [stage and module manifest](../Review/Expedition/Verdant/Installed.json), [sweep results](../Review/Expedition/Verdant/Sightlines.json) and [measured views](../Review/Expedition/Verdant/Measured.json) contain numeric checks and hashes. Game files, recordings, local saves and compiled modules remain outside this source project.

Run `python -B verify_verdant_package.py` with the local dependencies described in the [build notes](../README.md). This verifies the packed scene and the camera extension separately, including the original lens fixture, corrected view and unchanged gameplay data.

## Previous Canopy build

The 18 trails use a shared world-space mask to blend the trail surface with the adjoining ground at 36 approaches. The texture follows each face of the slope and fades independently on either side of the join. Day and night use separate colors. Small groups of ferns extend into supported ground outside the walking lane.

Two recessed banks cover exposed edges in Area 6. The floor of the path keeps its original shape. The builder also lowers 334 shallow backing faces that could show through the moss, moves their corresponding leaf layers, and checks that every selected intersection clears the trail by at least eight game units.

The camp and 4–5 camera repairs now apply to the standard variants as well as the Sync Trial. On 3–7 and 7–8, the upper trail banks sit below the lower approach where they previously hid the hunter. Eleven stray triangles visible above the cropped Area 3 background were removed. The original deck positions, map collision, quest files, camera controls and HUD are unchanged.

### Canopy verification

Each stage was independently regenerated from its pinned Fern input and compared with the packed output. The day archive has 568 entries and each night archive has 605. Only the visual models for Areas 1, 3, 5 and 11 changed. The Sync stage already had the Area 5 repair.

| Camera check per variant | Fern | Canopy |
| --- | ---: | ---: |
| Solid obstructions in 15,258 forward and reverse follow views | 15 | 0 |
| Solid obstructions in 30,516 turns at ±30° | 29 | 0 |
| Solid near-plane contacts across those 45,774 views | 12 | 0 |
| Solid obstructions in 15,258 level-pitch stress views | 50 | 28 |
| Solid near-plane contacts at level pitch | 18 | 16 |

The 172 camp checks found no blocked center views. Three deliberately low, extended camera positions at 600, 650 and 700 units still intersect the walkable ground at the lower-right corner of the viewing plane. The principal sweep uses a 490-unit camera distance. The stress sweeps can place a camera below terrain, so the counts describe possible geometry intersections, not the frequency of clipping during play.

Twenty-six measured night views were replayed against each finished stage with no solid obstruction. Two previous blockers on the standard builds were the camp approach and the 7–8 crossing. The hunter's feet are checked separately at both ridge crossings because a clear center ray alone can miss a waist-high bank.

### Limits observed in Canopy

A narrow dark step is still visible where the clearing meets the bank in Area 6. The original terrain has small angular silhouettes at the edges of the sky and distant rock faces, especially around Areas 3 and 8. The collision surface was preserved. Off-axis cameras, moving monsters and very low views on slopes can still produce clipping. These tests do not establish multiplayer combat behavior.

### Reproduce the Canopy checks

Use the [stage setup instructions](../README.md#work-with-local-stages). Run these from `Tools/Expedition` after preparing Fern and Canopy.

~~~sh
python -B verify_canopy_package.py
python -B verify_canopy_views.py
~~~

The [stage manifest](../Review/Expedition/Canopy/Installed.json) lists exact input and output hashes. The [modeled sweeps](../Review/Expedition/Canopy/Sightlines.json) include the test assumptions and optional historical camera recordings. Their count depends on the recordings available locally. The [26 camera vectors](../Review/Expedition/Canopy/ProbeViews.json) and [replay results](../Review/Expedition/Canopy/Measured.json) are independent of those optional recordings. Game assets, screenshots and saves stay outside this source tree.
