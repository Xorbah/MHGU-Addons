# Circular HUD

Circular HUD replaces the player's health and stamina bars with rings around the weapon icon and alert eye. It adds smaller health rings for hunters and Palicoes, a vertical item selector, floating damage numbers and monster status meters.

**Standalone source for Windows x64, Minegarde / MHGURecomp 0.22.2 and English MHGU 1.4.0.** You can build this folder on its own. For a connected-map hunt, use the [Connected Fields](../ConnectedFields/) launcher and its field-specific HUD instead. The two HUD variants use the same module name and should be loaded separately.

## Build

Use Linux or WSL with Bash, the x86-64 MinGW-w64 GCC cross-compiler, its binutils, a native C compiler for the layout tests and Vulkan headers. Run these commands from `CircularHUD/`.

~~~sh
bash build.sh
bash tests/check-build.sh
~~~

The build writes `PartyModules/CircularHUD/CircularHUD.dll`. Set `VULKAN_HEADERS` to the include directory containing `vulkan/vulkan.h` and `vk_video/` if your headers are outside `/usr/include`. For a custom toolchain, set `MINGW_CC` and `MINGW_OBJDUMP`. The check reads the compiled file and shaders and runs the nameplate tests without loading the module or starting the game.

## Launch

In Windows PowerShell, set the paths below to your existing installation and usual mod folder. The game root contains `MinegardeRuntime`, `data` and `mhgurecomp.ini`. The launcher defaults to the root's `mods` directory when `MHGU_MODS_DIR` is unset.

~~~powershell
$env:MHGU_GAME = 'D:\Games\MHGURecomp'
$env:MHGU_MODS_DIR = 'D:\Games\MHGURecomp\mods'
.\Start-HUD.ps1 -CheckOnly
.\Start-HUD.ps1
~~~

You can also pass `-GameRoot` and `-ModsDirectory` directly. The [launcher](Start-HUD.ps1) checks the runtime, game library and main executable hashes before starting. It checks the module list, DLL format and shader files. If a hash fails, use the original launcher until that build has been verified.

The game uses the selected installation's normal profile, settings and saves. Only the HUD's [module list](PartyModules/enabled.txt) is loaded for this session. The launcher sets options in the game process without editing the installed configuration. Exit the game and use your original launcher to return to your usual setup.

## During a hunt

| Display | How to read it |
| --- | --- |
| Player | The outer green ring shows health, red shows recoverable health and the inner yellow ring shows stamina. Both rings fill clockwise from the top. The weapon icon and alert eye sit in the center. The name below the ring has no second weapon icon. |
| Party | Up to three smaller rings show teammate and Palico health. A teammate’s weapon appears only inside their ring. Palicoes keep their cat faces. Teammate stamina is omitted because remote readings can be stale. |
| Items | Hold the normal item selector to expand the column. The gold frame follows the selected item. The original item controls still apply. |
| Damage | Gold marks your hits, orange marks Crag explosions and cyan marks teammates' hits. Palico hits and periodic poison damage are excluded. |
| Status | The most recent large monster you hit gets a buildup bar and percentage. A pale flash shows an increase and a red tail shows decay. A diamond marks an active status. The percentage measures progress toward a threshold, not time remaining. |

Meters cover poison, paralysis, sleep, stun, blast, exhaust, jump, mount and tranquilizer. A status-only hit can move a meter without producing a damage number.

| Launch switch | Effect |
| --- | --- |
| `-HorizontalItems` | Keep the original item layout. |
| `-HideDamage` | Turn off floating damage numbers. |
| `-HideStatus` | Hide monster meters and disable status sharing. |
| `-LocalMeters` | Only use locally measured status readings. |
| `-CheckOnly` | Verify the installation and exit without starting the game. |

Press **F6** or use **Insert → Plugin UI → Textures** to change between Standard and HD (2×). HD filters eligible textures on the GPU. It uses the original texture data and an estimated 384 MiB cache budget. The preference is stored locally in `PartyModules/CircularHUD/textures.txt`.

## Compatibility

Status sharing uses Minegarde's auxiliary channel when both clients run a compatible module. A guest may see predicted damage and may lack remote status readings if the monster owner does not supply them. Prowler and dual-screen modes retain the original layout.

See [test coverage and limitations](docs/testing.md) and [third-party notices](THIRD_PARTY_NOTICES.md). The checkout includes no game files, compiled DLL, user preferences or saved hunters.
