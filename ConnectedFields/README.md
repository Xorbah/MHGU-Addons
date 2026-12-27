# Connected Fields

Connected Fields brings Jurassic Frontier's camp and eleven numbered areas into one room. Hunters can follow 18 trails without loading a new zone at each gate. The HUD shows the connected routes, and the night Sync Trial tests monster movement and damage across two clients on one PC.

**Developer source for MHGURecomp 0.22.2 and game data 1.4.0.** This folder includes the field builders, HUD sources, shaders and tests. A playable installation requires locally prepared game data, stage inputs, texture streams and separate offline profiles. There is no bundled game, installer or save.

| Variant | Quests in the tested setup | HUD |
| --- | --- | --- |
| Day | Harvest Tour 201, Great Maccao 206, local Harvest Tour 10101 | [Day](module/day/) |
| Night | Harvest Tour 723, Tetsucabra 303, local Boot to the Head 10106 | [Night](module/night/) |
| Night Sync Trial | Boot to the Head 10106, two local clients at 30 FPS | [Night renderer](module/night/) with [Sync combat code](module/sync/combat.h) |

Departure, fainting and returning to town can still load. The Sync Trial is experimental. See the [latest multiplayer results](docs/playtest.md) for coverage and outstanding issues.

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
4. For an already provisioned installation, return to this project folder and run `./Tools/Start-Field.ps1 -CheckOnly` in PowerShell. Add `-Night -Hunter Host -LocalCorrection` or `-Night -Hunter Guest -LocalCorrection` to check a Sync profile. Keep the launcher checks enabled. They require the tested runtime, prepared local saves, offline settings, matching stages and texture streams. The Sync launcher also pins the original DLL hash, which a different toolchain can change.

The [route plan](Review/Expedition/Routes.json) and [build manifests](Review/Expedition/Fern/Installed.json) describe the tested local build. Historical hashes refer to that build, including its original local launcher. The source checkout uses configurable paths. Older replay tools that read the Review directory require the corresponding private recordings.

The public replay tools use `HunterA` for the host and `HunterB` for the guest. To analyze your own recordings, use those aliases consistently for the player subfolders, log filenames and report keys in a separate copy of your session.

## Further reading

- [Map conversion and validation guide](Tools/Expedition/CONVERSION.md)
- [Paired hunt verifier](Tools/Expedition/verify_grove_live.py) and [trail crossing audit](Tools/Expedition/audit_trail_visits.py)
- [Third-party software and rights](THIRD_PARTY_NOTICES.md)
