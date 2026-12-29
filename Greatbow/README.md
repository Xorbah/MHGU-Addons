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

**Development build only.** [Brace and replant tests](docs/Greatbow%20brace%20retest.md) cover the two-second guard, shorter recovery after Perfect Brace and a fresh **R** tap in the last 0.4 seconds of recovery to plant again. These changes are separate from the v0.1.1 download above.

See the [forge and controls guide](docs/Greatbow%20forge%20guide.md), [Hunter Styles](docs/Greatbow%20style%20checks.md), [Hunter Arts](docs/Greatbow%20Art%20progression.md) and [field comparison](docs/Greatbow%20field%20comparison.md).

## v0.2.0 development update

**The Windows download above is still v0.1.1 revision 2.** This source update includes the Brace and replant changes, progression checks and opt-in balance experiments. Normal builds keep the original damage values. The automated test hunter runs only in the test environment.

The [High Rank Guild comparison](docs/Greatbow%20Guild%20High%20Rank.md) covers 36 solo hunts against Rathian and Rajang, plus four timing trials. The new test hunter improved precision timing. All main hunts ended in three faints, leaving competitive clear times unresolved.

<details>
<summary>Progression, combat and balance test history</summary>

The [v0.2.0 progression audit](docs/Greatbow%20progression%20audit.md) tracks tested purchases, quest outcomes and open release checks across all three ranks. The [campaign combat trials](docs/Greatbow%20campaign%20trials.md) compare Greatbow, Bow and Heavy Bowgun on moving targets. The [repeat clears](docs/Greatbow%20repeat%20clears.md) verify the new test hunter tactics and the v0.2.0 pivot fix. The [competitive audit](docs/Greatbow%20competitive%20audit.md) compares 17 weapon classes on Rathian and 11 across five High Rank monsters, with a separate uncoated Bow comparison.

The [Greatbow attack selection retest](docs/Greatbow%20punish%20windows.md) compares frequent replants, late attack recoveries and confirmed attack endings. It also tracks shots during natural and controlled knockdowns. The [monster-specific retest](docs/Greatbow%20matchups.md) compares attack choices and planting distances against a downed Great Maccao.

The [second competitive audit](docs/Greatbow%20full%20roster.md) compares all six Greatbow styles with 16 other classes across 44 full Low Rank Great Maccao hunts. It includes failed attempts, ammunition checks and test hunter limitations.

The [High Rank field audit](docs/Greatbow%20high%20rank%20field.md) covers 78 scripted hunts against Rathian, Diablos and Rajang. All ended in three faints, so it reports damage rates and survival alongside the limits of the test hunters.

The [prepared High Rank comparison](docs/Greatbow%20prepared%20hunts.md) tracks 30 repeat hunts with 150 HP at engagement. It covers Aerial replants, Alchemy support shots and the first 90 seconds of combat against three monsters.

The [landing and support retest](docs/Greatbow%20follow-up%20hunts.md) compares 12 repeat High Rank hunts with the earlier Aerial and Alchemy results, including replant timing, powered hits and support activations.
The [Guild balance trial](docs/Greatbow%20Guild%20balance.md) compares ordinary shot damage, projectile velocity and recovery in isolated test builds. Default builds retain the previous tuning.
The [Guild defense and precision retest](docs/Greatbow%20Guild%20defense.md) covers six Low Rank hunts and two short operator-controlled checks. It tracks whether a resisted hit led to a release on the same draw.

The [Guild competitive audit](docs/Greatbow%20competitive%20Guild.md) compares both Greatbow damage profiles with Bow, Heavy Bowgun and Great Sword across 15 full Great Maccao hunts. Revised damage remains experimental.

</details>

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
python3 -B -m unittest discover -s tests -p 'test_*.py'
cc -std=c11 -Wall -Wextra -Werror tests/greatbow_balance.c module/greatbow.c -lm -o "$out/balance"
"$out/balance"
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

Run `test_feedback.exe` on Windows from a scratch folder. It writes a synthesized Perfect Brace sound there. The staged module contains the DLL and two shaders. Installing the module alone will not create the weapon. The released v0.1.1 Greatbow combat `subsdk3` SHA-256 is `f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2`. The feedback module also recognizes the v0.2.0 progression candidate `797c1f80990c32934b7c651d9214bcd4518f6b0addfac58ffb57107e3569075f`. The revised Brace candidate uses <code>624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be</code>. All three builds share the hunter layout and use separate impact effect addresses. Recheck native layouts and offsets before using another build.

The native builder in `tools/build_tonfa_native.py` also needs a local MS Test02 baseline with its build report, the matching GU main and Zig. Resource builders use local donor archives and the Python packages in `requirements.txt`. Native emulation checks additionally require Unicorn.

## Existing hunters

Use the optional [hunter import companion](release/MIGRATION.md) with a regular MHGURecomp or Greatbow v0.1.0 save. It creates a separate **Play Imported Hunters.exe** launcher, a working copy and an original snapshot inside v0.1.1. Back up these folders before uninstalling. The original v0.1.1 ZIP predates Hunter Import. Installer revision 2 includes it.

## Multiplayer status

Use matching versions on all clients. [Three-player congestion testing](Greatbow%20Feedback/Multiplayer%20pivot.md) matched release angles and initial trajectories in 42 observer views. The [four-hunter test at 30 and 60 FPS](Greatbow%20Feedback/Multiplayer%20height.md) recorded all 78 remote flights and six matching hits on every client. The v0.1.1 installer includes these flight and impact fixes. The tests used four local clients with simulated congestion. Multiplayer remains experimental. See also the [solo planted aim checks](Greatbow%20Feedback/Planted%20aim.md).

Live tests expect an existing Windows lab with independent test saves, game installations and input files. Set `GREATBOW_LAB_ROOT` to its root. Review `local_pair.py` for the expected layout and use disposable profiles.

## Credits

Project code uses [GPL-3.0-or-later](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream code, dependency licenses and asset exclusions.
