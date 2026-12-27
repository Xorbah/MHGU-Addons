# MHGU Addons · Greatbow

Greatbow adds a grounded ranged weapon to MHGURecomp. Plant the lower limb, commit to a slow draw and fire a single heavy greatarrow. The regular Bow keeps its own category. Greatbow has 29 forge entries, branching upgrades, six Hunter Styles and dedicated Hunter Arts.

**[Download Greatbow v0.1.1 with Hunter Import for Windows x64](https://github.com/Xorbah/MHGU-Addons/releases/download/greatbow-v0.1.1-r2/Greatbow-v0.1.1-r2-win64.zip)** · [Installation guide](release/INSTALL.txt) · [Release notes and checksums](https://github.com/Xorbah/MHGU-Addons/releases/tag/greatbow-v0.1.1-r2)

**Already using v0.1.1?** [Download Hunter Import only](https://github.com/Xorbah/MHGU-Addons/releases/download/greatbow-v0.1.1-r2/Greatbow-v0.1.1-Hunter-Import-win64.zip) and follow the [save migration guide](release/MIGRATION.md). No reinstall is required.

This prerelease requires the supported MHGURecomp 0.20.5 build and English MHGU 1.4.0 data. Extract the entire ZIP and open **Install Greatbow.exe**. Select your `mhgurecomp.exe`. Setup verifies the build, downloads the pinned Definitive Edition and Magnet Spike dependencies and generates the mod from your local files. Open **Greatbow-0.1.1 → Play Greatbow.exe** beside the game to start a separate hunter profile. Setup leaves your original installation and any Greatbow-0.1.0 profile in place. To bring over existing hunters, run **Hunter Import → Import Hunters.exe** from the extracted setup folder after installation.

The source checkout includes the [installer and packaging tools](release). The game, port and personal saves are excluded.

## Playing Greatbow

- Press **R** to plant. A standard plant takes 0.8 seconds, followed by a 4-second draw. Releasing early queues the shot for full draw.
- Tilt the **left stick** sideways after planting to pivot up to 35° either way at up to 15° per second. Center the stick to hold your heading. The hunter's feet and the bow tip stay planted.
- Use **B** to Brace during the draw. The [feedback meter](Greatbow%20Feedback/README.md) shows timing and stamina.

See the [forge and controls guide](docs/Greatbow%20forge%20guide.md), [Hunter Styles](docs/Greatbow%20style%20checks.md), [Hunter Arts](docs/Greatbow%20Art%20progression.md) and [field comparison](docs/Greatbow%20field%20comparison.md).

## Source layout

| Directory | Contents |
| --- | --- |
| [module](module) | Combat cycle, smithy catalog, damage and shared Tonfa and Magnet Spike integration |
| [tools](tools) | Model, icon, animation and Hunter Art builders, integration tools and validators |
| [Greatbow Feedback](Greatbow%20Feedback) | Windows module, planted aiming, Brace feedback, multiplayer synchronization and lab tests |
| [Circular HUD](Circular%20HUD) | Engine API and MinHook dependencies for the feedback build |
| [tests](tests) | Draw cycle and motion checks |

## Offline checks

From the repository root, run `cd Greatbow` first. Run these checks in Linux or WSL with Python 3 and a C compiler. They require no game data.

```bash
set -eu
out="$(mktemp -d)"
cc -std=c11 -Wall -Wextra -Werror tests/greatbow_cycle.c module/greatbow.c -lm -o "$out/cycle"
"$out/cycle"
python3 tools/validate_greatbow_combat.py
cc -std=c11 -Wall -Wextra -Werror "Greatbow Feedback/test_shot_link.c" -lm -o "$out/link"
"$out/link"
```

## Build the Windows feedback module

Use Bash, x86-64 MinGW-w64 and Vulkan headers. Set `VULKAN_HEADERS` to the include directory containing `vulkan/vulkan.h` if it is outside `/usr/include`.

```bash
out="$(mktemp -d)"
bash "Greatbow Feedback/build.sh" "$out/stage"
bash "Greatbow Feedback/build.sh" "$out/fixture" --test
echo "$out"
```

Run `test_feedback.exe` on Windows from a scratch folder. It writes a synthesized Perfect Brace sound there. The staged module contains the DLL and two shaders. Installing the module alone will not create the weapon. The tested Greatbow combat `subsdk3` SHA-256 is `f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2`. Recheck native layouts and offsets before using another build.

The native builder in `tools/build_tonfa_native.py` also needs a local MS Test02 baseline with its build report, the matching GU main and Zig. Resource builders use local donor archives and the Python packages in `requirements.txt`. Native emulation checks additionally require Unicorn.

## Existing hunters

Use the optional [hunter import companion](release/MIGRATION.md) with a regular MHGURecomp or Greatbow v0.1.0 save. It creates a separate **Play Imported Hunters.exe** launcher, a working copy and an original snapshot inside v0.1.1. Back up these folders before uninstalling. The original v0.1.1 ZIP predates Hunter Import. Installer revision 2 includes it.

## Multiplayer status

Use matching versions on all clients. [Three-player congestion testing](Greatbow%20Feedback/Multiplayer%20pivot.md) matched release angles and initial trajectories in 42 observer views. The [four-hunter test at 30 and 60 FPS](Greatbow%20Feedback/Multiplayer%20height.md) recorded all 78 remote flights and six matching hits on every client. The v0.1.1 installer includes these flight and impact fixes. The tests used four local clients with simulated congestion. Multiplayer remains experimental. See also the [solo planted aim checks](Greatbow%20Feedback/Planted%20aim.md).

Live tests expect an existing Windows lab with independent test saves, game installations and input files. Set `GREATBOW_LAB_ROOT` to its root. Review `local_pair.py` for the expected layout and use disposable profiles.

## Credits

Project code uses [GPL-3.0-or-later](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream code, dependency licenses and asset exclusions.
