# Packaging Greatbow for Windows

The [installer revision 2 release](https://github.com/Xorbah/MHGU-Addons/releases/tag/greatbow-v0.1.1-r2) includes both the full Windows installer and a standalone Hunter Import ZIP. See [INSTALL.txt](INSTALL.txt) for setup and removal.

## Optional hunter import

The [hunter import companion](MIGRATION.md) works with existing v0.1.1 installations. Run `.\release\build-migration.ps1 -Output C:\Dev\HunterImport -Test` from the Greatbow folder to build its standalone ZIP and checksum and run synthetic tests. Close the game first. The main build includes the same tool under `Greatbow-Setup\Hunter Import`. The original published v0.1.1 ZIP predates this companion. The revision 2 installer ZIP was renamed after testing and the checksum file lists its published name.

## Maintainer build

Use Windows x64, .NET Framework 4.8, Python 3.12 or newer and Git from a clean, committed checkout. From the repository root, run `Set-Location Greatbow` first. Run the following command with three local directories. The output must be new.

```powershell
.\release\build.ps1 -Profile C:\Dev\Greatbow -Dependencies C:\Dev\Upstream -Output C:\Dev\Package
```

The profile is a prepared development build. It must contain the retail donor data in `data`, the integrated native build in `mods/MHGU Definitive Edition/exefs`, the compiled resources in `mods/Greatbow Animation` and `mods/Tonfa Equipment Icon`, and the matching Windows feedback build in `engine_modules/GreatbowFeedback`. The dependencies directory contains the two original ZIPs listed in INSTALL.txt. The public installer downloads them or uses local copies after checking their SHA-256 hashes.

The build uses the verified integration as input. It does not produce a complete development profile from an empty checkout. The feedback compiler instructions are in the [Greatbow README](../README.md). Native sources are under module. The shared native builder uses the original Test02 baseline. Keep the production fingerprints in Greatbow.cs in sync with tested builds.

## Patch format

The gzip stream starts with GB01. Lengths and indexes are little-endian 32-bit integers. Each delta stores the new length, bytewise XOR against a zero-extended donor and a SHA-256 output digest. Zero length means reuse the entire donor. The installer applies the two upstream deltas, adds the project's integrated IPS and third native module, then constructs the resource archives from checked local donors. Existing entries keep their compressed data. Changed entries use zlib streams. Verify the decompressed names, types, order and bytes because compressors can produce different streams.

The English profile limits the forge list to 15 entries in the combined patch. It retains the first 14 stock categories and Greatbow. Source exports omit machine configuration, raw captures, save data and installed game files.
