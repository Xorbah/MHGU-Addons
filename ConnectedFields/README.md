# Connected Fields

Connected Fields brings Jurassic Frontier's camp and eleven numbered areas into one room. Hunters can follow 18 trails without loading a new zone at each gate. The HUD shows the connected routes, and the night Sync Trial tests monster movement and damage across two clients on one PC.

**Optional ground travel preview.** Great Maccao can run between Areas 1 and 5 through Areas 2 and 4 in a same-PC night hunt. Stage 17 reshapes the Area 2 bank. Controller 19 limits long guest steps, checks for late starts and corrects grounded attacks on the bank. Long stalls can still interrupt a run or cause visible jumps. See the [two-hunter results and limits](docs/ground-travel.md) and [build and replay instructions](Tools/Expedition/trek/README.md).

**Developer source for MHGURecomp 0.22.2 and game data 1.4.0.** This folder includes the field builders, HUD sources, shaders and tests. A playable installation requires locally prepared game data, stage inputs, texture streams and separate offline profiles. There is no bundled game, installer or save.

| Variant | Quests in the tested setup | HUD |
| --- | --- | --- |
| Day | Harvest Tour 201, Great Maccao 206, local Harvest Tour 10101 | [Day](module/day/) |
| Night | Harvest Tour 723, Tetsucabra 303, local Boot to the Head 10106 | [Night](module/night/) |
| Night Sync Trial | Boot to the Head 10106, two local clients at 30 FPS | [Night renderer](module/night/) with [Sync combat code](module/sync/combat.h) |

[Current build and tests](docs/playtest.md#elm-and-cedar) cover the Area 4 bank and Area 5 trunk, stale guest HP and movement, and the first two map draws after landing. The two-player Sync Trial is still experimental. The earlier Hazel hunt included five flights and a confirmed quest clear. Westbound ascent drift, a same-HP position jump and a seven-point recording gap remain open.

The [Birch update](docs/playtest.md#birch-monster-synchronization) checks the final point of damage against the owner's HP and corrects stale monster markers in Area 5. Gunnar and Lyra cleared a local hunt in **13:57.68**. Both clients recorded the same 434 events for exactly 1,220 HP and returned to the same hub. Brief guest HP reversals still occur. No inter-area flight occurred in this hunt.

The [Alder update](docs/playtest.md#alder-monster-synchronization) introduced an Area 5 recovery for old monster positions replayed after a pause. Two hunters tested Alder in live combat. Both clients recorded all 106 damage events, matching the 327 HP lost. A natural pause recovered normally. The rare large rewind remains verified in a reconstructed replay only. Both hunters also cleared a hunt on the earlier Larch build in **22:25.46**. Four hits while the monster stayed at 1 HP and a delayed final zero kept that run from passing the strict synchronization check.

The [Larch update](docs/playtest.md) adds flight checks for Great Maccao approaching Area 1 from Areas 4 and 2. Both routes passed recorded tests. Two local hunters cleared a live hunt in 20:36.28 on the first build and received all 588 damage events. That hunt used a different flight route. A brief ground mismatch after a stall and occasional stale HP readings remain under investigation.

The [Thicket update](docs/environment.md) softens the fine grass pattern at the western entrance to Area 6. The night Sync Trial continues processing damage while a window stops drawing, retains the recap across short faints and checks for stale monster positions in Area 5 and along the trail to Area 4. Two local hunters cleared Boot to the Head in 19:57.76 with small-monster synchronization off on both test profiles. That earlier trial exposed a delayed landing between Areas 4 and 1. Meadow fades the trail leaves into the native grass at the western entrance to Area 6. It retains the existing walking floor, projectile collision and camera. The Sylvan update grades the western entrance to Area 6, matches both collision floors to the trail and softens distant rock silhouettes. Two hunters tested the close camera on the final night Sync build. The stage still includes the Canopy blending across all 36 trail ends. Departure, fainting and returning to town can still load. The Sync Trial is experimental. See the [latest multiplayer results](docs/playtest.md) for coverage and outstanding issues.

## Run the portable tests

Use Python 3.11 or later. Run the following from the `ConnectedFields` folder in your chosen Python environment.

~~~sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s Tools/Expedition -p "test_*.py" -q
~~~

The tests use synthetic geometry and [small regression fixtures](Tools/Expedition/fixtures/README.md). They run without a game installation or a live client. Files named `integration_*.py` need local stages or the original session archives and are outside standard test discovery.

## Compile a HUD module

Keep [CircularHUD](../CircularHUD/) and `ConnectedFields` side by side in the same checkout. There is no need to build or launch the standalone HUD first. In Linux or WSL, install Bash, the x86-64 MinGW-w64 GCC cross-compiler and Vulkan headers. Run one of the following commands from this folder.

~~~sh
bash module/build.sh day
bash module/build.sh night
bash module/build.sh sync
~~~

Set `VULKAN_HEADERS` to the directory containing `vulkan/vulkan.h` if it is outside `/usr/include`. Set `MINGW_CC` to select a different MinGW-w64 compiler. The script places a DLL, shader sources and module list in `build/<variant>/engine_modules/`. It does not install anything in the game. The field module also needs the matching `frontier.bin` texture stream generated from local game data.

The [standalone HUD](../CircularHUD/) supplies the base code for the source generator, shared headers, MinHook and common shaders. The [module folder](module/) holds the reviewed field variants so the compiler can build them independently of the archive tools. The Sync Trial shares the night renderer and fragment shader, and adds the latest checks around flight, landing and damage at zero HP. Use the field module alone when playing Connected Fields.

## Work with local stages

Keep game and working files outside the repository. Configure the following variables before running any stage builder or the [Windows launcher](Tools/Start-Field.ps1).

| Variable | Expected location |
| --- | --- |
| `MHGU_DEV` | Development root containing `upstream/definitive-edition/tools` and `work/connected-field-0222`. Defaults to this project's ignored `.local` folder. |
| `MHGU_GAME` | Local installation containing `MinegardeRuntime` and `data/romfs/nativeNX`. Defaults to `MHGU_DEV/MHGURecomp`. |
| `FIELD_PROFILE` | Base stage profile. Use `frontier` for day or `frontier-night` for night. |

The external [Definitive Edition tools](THIRD_PARTY_NOTICES.md) must be present under the development root. Use trusted sources because Python imports their format readers. Keep assertions enabled. Use a fresh, isolated development root when generating a base stage. The builders write working files in the selected profile.

1. From [Tools/Expedition](Tools/Expedition/), run `python -B build.py` for each base profile. The builder reads local game archives and creates the field geometry, quest edits, routes and texture stream. Keep generated files private.
2. The [Fern trail pass](Tools/Expedition/fern_paths.py) checks the exact source archive hash before modifying a stage. Day and night read `frontier` and `frontier-night`. Sync requires the separately prepared `cairn-night` camera-repaired stage. The development history includes intermediate camera passes and tests that depend on earlier local builds and reports. A clean checkout alone cannot regenerate every historical input.
3. With matching base inputs, run `python -B fern_paths.py day --build`, substituting `night` or `sync` as needed. Each command creates a fresh `fern-field-<variant>` folder. Omit `--build` to verify an existing result. Use `python -B fern_paths.py all` to check all three existing stages.
4. Build Canopy with `python -B canopy_trails.py all --build` using the verified Fern inputs. Preserve both sets of stages. Verdant uses the Fern trail before decoration to keep the projected plants attached to the revised slopes.
5. Run `python -B verdant_trails.py all --build` to create the three `verdant-stage-*` folders. Run `python -B build_verdant_view.py all --build` to build their `verdant-view-*` modules. This step uses WSL and the MinGW toolchain from the prepared Expedition HUD builds in `frontier`, `frontier-night` and `cairn-release`. It leaves the previous modules intact.
6. Run `python -B sylvan_trails.py all --build` using the final Verdant archives and view modules. It creates `sylvan-field-day`, `sylvan-field-night` and `sylvan-field-sync`. Verify the three packed stages with `python -B verify_sylvan_package.py`. Each stage pairs its scenery with the same regraded `map_com` archive. The model edits and the matching floor must be installed together.
7. Run `python -B meadow_trails.py all --build` with the three final Sylvan stages and existing Verdant modules. Verify the resulting day, night and sync stages with `python -B verify_meadow_package.py`. The [Meadow manifest](Review/Expedition/Meadow/Installed.json) pins each archive and camera module.
8. Run `python -B build_thicket_view.py --build` with the verified Verdant Sync source tree. Run `python -B thicket_trails.py all --build` with all three Meadow stages, then `python -B verify_thicket_package.py`. The [Thicket manifest](Review/Expedition/Thicket/Installed.json) pins the new scenery for all variants and the new module for local correction. Solo play keeps the existing Verdant modules.
9. Run `python -B build_larch_view.py --build` with the verified Thicket Sync tree. Run `python -B verify_larch_package.py` to check all three variants. The [Larch manifest](Review/Expedition/Larch/Installed.json) changes the paired module only. The [flight tests](Tools/Expedition/test_larch_flight.py) use recordings from both approaches to Area 1. The [ground test](Tools/Expedition/test_larch_ground.py) evaluates an offline candidate.
10. Run `python -B build_alder_view.py --build` with the verified paired Larch module. Run `python -B verify_alder_package.py` before launching. The [Alder manifest](Review/Expedition/Alder/Installed.json) pins the new Sync module and preserves both ordinary variants.
11. From the verified paired Alder module, run `python -B build_birch_view.py --build` and then `python -B verify_birch_package.py`. The [Birch manifest](Review/Expedition/Birch/Installed.json) pins the new Sync module. Keep the earlier module for verification.
12. From the verified paired Birch module, run `python -B build_hazel_view.py --build` and `python -B verify_hazel_package.py`. Keep the [Hazel record](Review/Expedition/Hazel/Installed.json) and its original scenery for comparison.
13. Run `python -B verify_cedar_sight.py all` on the original stage inputs. Run `python -B cedar_trails.py all --build` and `python -B build_cedar_view.py --build` once in a fresh output location. The scenery builder needs the three Thicket stages. The paired build needs the original Hazel module. Use `python -B verify_cedar_package.py` to check the three stages, the paired module and the [Cedar launcher record](Review/Expedition/Cedar/Installed.json). These commands leave your profiles and saves alone.
14. From the verified paired Cedar module, run `python -B build_elm_view.py --build` and `python -B verify_elm_package.py`. The [Elm manifest](Review/Expedition/Elm/Installed.json) pins the current paired module. It reuses the Cedar stages and both solo modules.
12. For an already provisioned installation, return to this project folder and run `./Tools/Start-Field.ps1 -CheckOnly` in PowerShell. Add `-Night -Hunter Host -LocalCorrection` or `-Night -Hunter Guest -LocalCorrection` to check a Sync profile. Keep the launcher checks enabled. They require the tested runtime, prepared local saves, offline settings, matching stages and texture streams. Each variant checks the hashes for its DLL, scenery and collision data. A local rebuild can have different DLL bytes, including the linker timestamp. Verify the local build and update the corresponding launcher pins before using a different binary.

The [route plan](Review/Expedition/Routes.json), [Verdant manifest](Review/Expedition/Verdant/Installed.json), [Canopy inputs](Review/Expedition/Canopy/Installed.json) and [Fern inputs](Review/Expedition/Fern/Installed.json) describe the tested local build. Historical hashes refer to that build, including its original local launcher. The source checkout uses configurable paths. Older replay tools that read the Review directory require the corresponding private recordings.

The public replay tools use `HunterA` for the host and `HunterB` for the guest. To analyze your own recordings, use those aliases consistently for the player subfolders, log filenames and report keys in a separate copy of your session.

## Further reading

- [Map conversion and validation guide](Tools/Expedition/CONVERSION.md)
- [Paired hunt verifier](Tools/Expedition/verify_grove_live.py) and [trail crossing audit](Tools/Expedition/audit_trail_visits.py)
- [Third-party software and rights](THIRD_PARTY_NOTICES.md)
