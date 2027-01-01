# MHGU Addons · Greatbow

Greatbow adds a grounded ranged weapon to MHGURecomp. Plant the lower limb, commit to a slow draw and fire a single heavy greatarrow. The regular Bow keeps its own category. Greatbow has 29 forge entries, branching upgrades, six Hunter Styles and dedicated Hunter Arts.

## Greatbow v1.0.0

[Windows installer](https://github.com/Xorbah/MHGU-Addons/releases/tag/greatbow-v1.0.0) · [Installation](release/INSTALL.txt) · [Hunter Import](release/MIGRATION.md) · [Previous v0.1.1 installer](https://github.com/Xorbah/MHGU-Addons/releases/tag/greatbow-v0.1.1-r2)

Use the supported MHGURecomp 0.20.5 Windows build and English MHGU 1.4.0 data. Extract the entire installer ZIP. Open **Install Greatbow.exe** and choose **mhgurecomp.exe**. The installer checks the game files and downloads the pinned dependencies. Open **Play Greatbow.exe** in the new **Greatbow-1.0.0** folder. To bring over existing hunters, close the game and use **Import Hunters.exe** from the Hunter Import folder. Keep your original saves.

[Stable release checks](docs/Greatbow%20v1.0.0%20audit.md) cover the four-hunter clear and save migration. The [candidate audit](docs/Greatbow%20v1.0.0-rc.1%20audit.md) covers installation, uneven terrain and two-player tests.

## Playing Greatbow

- Hold **R** to plant and draw. A standard draw takes three seconds including the plant. Movement stays locked through launch. Use the left stick to pivot up to 35 degrees either way.
- Release before 1.5 seconds to queue a full shot. When **EARLY** appears, release for an Emergency Release or keep holding for full power.
- Press **B** to Brace. The [meter](Greatbow%20Feedback/README.md) shows passive draw armor with jade chevrons. You still take damage.
- Hold left or right after firing to strafe. Tap **R** again during the last 0.4 seconds of recovery to replant when eligible.

See the [forge and controls guide](docs/Greatbow%20forge%20guide.md), [Hunter Styles](docs/Greatbow%20style%20checks.md), [Hunter Arts](docs/Greatbow%20Art%20progression.md) and [field comparison](docs/Greatbow%20field%20comparison.md).

## v0.2.0 development update

The balance trials below document earlier builds. The release uses the frozen `polish95` profile. The automated test hunter runs only in the test environment.

The [High Rank Guild comparison](docs/Greatbow%20Guild%20High%20Rank.md) covers 36 solo hunts against Rathian and Rajang, plus four timing trials. The new test hunter improved precision timing. All main hunts ended in three faints, leaving competitive clear times unresolved.

The [High Rank targeting retest](docs/Greatbow%20targeting.md) covers 18 comparison hunts and six aiming-only follow-ups. The automated Guild hunter uses the new targeting policy for Rajang and retains the earlier tactics for Rathian and Diablos.

The [High Rank defense retest](docs/Greatbow%20survival.md) covers 18 more solo hunts. The test hunter uses the revised evasion, healing and Brace decisions for Rajang and Rathian and retains the previous defense against Diablos. All 18 attempts ended in three faints.

The [Guild handling and damage trials](docs/Greatbow%20handling.md) compare 18 baseline and handling hunts followed by nine damage trials. Both changes remain experimental. The normal 4.8-second draw and planted lock are unchanged.

The [High Rank Diablos comparison](docs/Greatbow%20Diablos.md) isolates pivot speed, recovery and two forms of draw protection in 30 hunts. The player defaults remain unchanged.

The [Diablos firing opportunity retest](docs/Greatbow%20openings.md) compares six earlier hunts with 12 new attempts. The revised test hunter completed 22 of 23 draws and hit all nine shots after surfacing. Net damage per minute declined and all hunts ended in three faints.

The [Diablos post-shot and targeting trial](docs/Greatbow%20exits.md) adds an optional test controller for Recoil Step, flank movement and joint targeting. The hunter lost less HP after firing, but direct damage per minute fell. The earlier openings hunter remains the default.

The [Diablos burrow and visibility trial](docs/Greatbow%20sight.md) compares six more hunts with the exit hunter. The optional Sight hunter lost most of its early tail targets during the draw and dealt less direct damage per minute.

The [Diablos positioning and predictive aim trial](docs/Greatbow%20range.md) compares the optional Range hunter with both earlier experiments. It landed 17 of 21 shots, but only one hit was confirmed in the tail group. Weapon timing and damage remain unchanged.

The [controlled Guild damage trial](docs/Greatbow%20power.md) tests an optional ten-point increase to fully drawn greatarrows. Median hit damage rose from 48 to 51 HP against High Rank Diablos. Direct damage per minute was nearly unchanged. The installer retains its existing values.

The [Diablos firing frequency trial](docs/Greatbow%20tempo.md) uses the same Power build with a revised test hunter. Shots per same-area minute rose from 1.26 to 1.70. The hunter landed 23 of 26 shots but lost more HP after firing.

The [Diablos post-shot defense trial](docs/Greatbow%20escape.md) tested a sideways roll against incoming charges. Only one live shot triggered it and the hunter took the hit before rolling. The controller remains optional.

The [3.6-second draw trial](docs/Greatbow%20draw.md) keeps the 0.8-second plant and shortens the pull by 1.2 seconds. Across six High Rank Diablos hunts, direct damage per quest minute rose from 24.8 to 30.3. All six still ended on the third faint. Select the optional `draw108` profile to reproduce this trial.

The [precision timing retest](docs/Greatbow%20release%20timing.md) raised the test hunter’s precision rate from 65.5% to 97.1% on the same 3.6-second build. All six Diablos hunts still ended on the third faint. The optional `Release108` controller changes only test inputs.

The [post-shot evasion retest](docs/Greatbow%20post-shot%20evasion.md) compared six more High Rank Diablos hunts on the same build. Mean HP lost after firing fell from 18.95 to 5.39, but the hunter faced fewer charges and dealt less damage per minute. The new `Evade108` controller remains optional.

The [3.0-second Greatbow trial](docs/Greatbow%20strafe.md) adds left-stick strafing after the arrow launches. The hunter moved in the requested direction after 37 of 38 shots. The `strafe90` development build led the four tested weapons in net damage per minute against High Rank Diablos. All 12 hunts ended on the third faint.

The [Rathian, Rajang and Glavenus comparison](docs/Greatbow%20field%20strafe.md) recorded 20 hits and 20 confirmed strafes in 23 Greatbow shots. Greatbow led in pooled net HP removed per minute, and Hammer lasted longest. All 24 automated Guild hunts ended on the third faint. The [Rathian strafe retest](docs/Greatbow%20strafe%20direction.md) traced a reversal to overlapping test inputs and verified shorter aiming pulses.

The [final-second draw armor trial](docs/Greatbow%20draw%20armor.md) lets the hunter resist ordinary knockbacks and wind pressure during the last second of the pull while still taking damage. One scored Rajang shot landed after a 55 HP hit. The local `armor90` build retains the 3.0-second draw and planted lock.

The [Emergency Release trial](docs/Greatbow%20emergency%20release.md) lets you release **R** from 1.5 seconds until full charge to fire a weaker greatarrow. Holding to 3 seconds retains full damage. The local `emergency90` build keeps the planted lock and final-second armor.

The [threat-based Emergency Release retest](docs/Greatbow%20threat%20release.md) covers six solo hunts using the same weapon build. The automated hunter landed four early arrows but fired less often overall.

The [v0.9.0 combat audit](docs/Greatbow%20v0.9.0%20combat.md) covers the local `final90` profile. Greatarrows gain 25% raw power and Greatbows gain 10 affinity points. Post-shot strafes travel up to 384 units. The standard draw remains three seconds with planted movement locked.

The [v0.9.5 visual review](docs/Greatbow%20v0.9.5%20visuals.md) covers the local `polish95` profile. The charge meter shows Emergency Release and passive armor separately. The bow follows the hunter through recoil and strafing. The v1.0.0 installer uses this native build and a matching feedback module that also synchronizes Emergency Release.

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
export GB_GUILD_TRIALS=1  # Include the pinned release profile
bash "Greatbow Feedback/build.sh" "$out/stage"
bash "Greatbow Feedback/build.sh" "$out/fixture" --test
echo "$out"
```

Run `test_feedback.exe` on Windows from a scratch folder. It writes a synthesized Perfect Brace sound there. The staged module contains the DLL and two shaders. Installing the module alone will not create the weapon. The released v0.1.1 Greatbow combat `subsdk3` SHA-256 is `f94bca3825a3678eb6a9c2af5b79212f1e474cc7f1fed2d6dbff9deab0fd03d2`. The feedback module also recognizes the v0.2.0 progression candidate `797c1f80990c32934b7c651d9214bcd4518f6b0addfac58ffb57107e3569075f`. The revised Brace candidate uses <code>624294445110040d108b3e915f3649ae3508f4eaff8503e778f9fe465fd785be</code>. All three builds share the hunter layout and use separate impact effect addresses. Recheck native layouts and offsets before using another build.

The native builder in `tools/build_tonfa_native.py` also needs a local MS Test02 baseline with its build report, the matching GU main and Zig. Resource builders use local donor archives and the Python packages in `requirements.txt`. Native emulation checks additionally require Unicorn.

## Existing hunters

Use the [Hunter Import guide](release/MIGRATION.md) for backup and recovery steps.

## Multiplayer status

Use matching versions on all clients. [Three-player congestion testing](Greatbow%20Feedback/Multiplayer%20pivot.md) matched release angles and initial trajectories in 42 observer views. The [four-hunter test at 30 and 60 FPS](Greatbow%20Feedback/Multiplayer%20height.md) recorded all 78 remote flights and six matching hits on every client. The v0.1.1 installer includes these flight and impact fixes. The tests used four local clients with simulated congestion. Multiplayer remains experimental. See also the [solo planted aim checks](Greatbow%20Feedback/Planted%20aim.md).

Live tests expect an existing Windows lab with independent test saves, game installations and input files. Set `GREATBOW_LAB_ROOT` to its root. Review `local_pair.py` for the expected layout and use disposable profiles.

## Credits

Project code uses [GPL-3.0-or-later](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for upstream code, dependency licenses and asset exclusions.
