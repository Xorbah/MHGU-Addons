# Greatbow v1.0.0 hunter import

This optional Windows x64 tool works with the Greatbow v1.0.0 installation. It copies **all occupied slots together** into a new profile. You can keep playing your original hunters separately. Progress does not sync between copies.

## Bring your hunters over

1. Save normally and close all MHGURecomp windows. Keep a separate backup of your original save folder.
2. Extract the release ZIP, open **Greatbow-Setup** and then **Hunter Import**, and run **Import Hunters.exe**.
3. Select **Play Greatbow.exe** in the installed **Greatbow-1.0.0** folder.
4. Select the file named **system** in the source save folder.

   | Source | Where to look |
   | --- | --- |
   | Regular MHGURecomp | `%APPDATA%\MHGURecomp\save\save_0` |
   | Greatbow v1.0.0-rc.1 | `Greatbow-1.0.0-rc.1\save\save_0` or its active `Hunters-...\save\save_0` |
   | Greatbow v0.1.1 | `Greatbow-0.1.1\save\save_0` or the active `Hunters-...\save\save_0` |
   | Greatbow v0.1.0 | `Greatbow-0.1.0\save\save_0` beside the game |
   | Custom save location | Open the folder specified by `SaveLocation` in your source configuration, then `save_0` |
   | Previous import snapshot | `Hunters-…\Original\save_0` |

5. Check the slot names and paths in the preview. Choose **OK** to copy. Cancel leaves everything unchanged.
6. In the folder that opens, run **Play Imported Hunters.exe**. Use that launcher every time you want these hunters. The regular **Play Greatbow.exe** still opens the original v1.0.0 profile.

Before continuing, check your equipment, quest progress and inventory. The game can unequip armor that is incompatible with the current weapon. Check the equipment box before changing your set.

## Recovery

Each import creates a new `Greatbow-1.0.0\Hunters-…` folder. Its `save\save_0` holds ongoing progress. Its `Original\save_0` contains the verified starting snapshot. To start over from that snapshot, import its **system** file again. To recover later progress, use a complete matching backup from the imported profile. Every import gets a separate folder.

**Back up each Hunters folder before removing Greatbow-1.0.0.** Imported launchers use the parent installation's mods and engine modules. Keep them in place. Never transfer a Greatbow hunter back into an unmodified game.

## Compatibility and limits

- Supports regular English MHGU 1.4.0 saves and Greatbow v0.1.0 or v0.1.1 on the supported Windows MHGURecomp 0.20.5 build. Other mods, custom equipment IDs, edited saves and console exports have not been qualified.
- The importer checks the main and backup file sizes, slot tables and linked mod files. Keep `system`, `system_backup`, any `system_premigration` and all matching `mhgu_de_N.bin` files together. A missing or inconsistent set can be rejected. Recover a complete set from the same point in time. Do not mix files from different hunters.
- It verifies both copies against the source before publishing the new folder. It does not merge slots, repair corrupt progress, edit hunter data, or import login identities, settings or backup history. Format checks cannot detect every form of corruption.
- No connection or administrator privileges are needed for import. The tool is unsigned. A failure during copying may leave a private `.import-…` folder. Leave it unused. After confirming your source is intact you can remove that incomplete folder.
- To build the companion with .NET Framework 4.8, run `.\build-migration.ps1 -Output C:\Temp\GreatbowImport -Test` from the release source folder. Use a new output directory and close the game first. The tests use synthetic data.
