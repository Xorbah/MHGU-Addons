# Packaging Greatbow for Windows

Build the v1.0.0-rc.1 installer and matching Hunter Import together. See [INSTALL.txt](INSTALL.txt) for setup and [MIGRATION.md](MIGRATION.md) for save recovery. The v0.1.1 companion remains available with its original release.

## Maintainer build

Use Windows x64, .NET Framework 4.8, Python 3.12 or newer and Git from a clean, committed checkout. From the repository root, run `Set-Location Greatbow` first. Run the following command with three local directories. The output must be new.

```powershell
.\release\build.ps1 -Profile C:\Dev\Greatbow -Dependencies C:\Dev\Upstream -Output C:\Dev\Package
```

The profile uses the frozen `polish95` native binary and its matching feedback build with `GB_GUILD_TRIALS=1`. It must contain the retail donor data in `data`, the integrated native build in `mods/MHGU Definitive Edition/exefs`, the 58 compiled archives and icon in `mods/MHGU Definitive Edition/romfs/nativeNX`, and the matching Windows feedback build in `engine_modules/GreatbowFeedback`. The dependencies directory contains the two original ZIPs listed in INSTALL.txt. The public installer downloads them or uses local copies after checking their SHA-256 hashes.

The build uses the verified integration as input. It does not produce a complete development profile from an empty checkout. The feedback compiler instructions are in the [Greatbow README](../README.md). Native sources are under module. The shared native builder uses the original Test02 baseline. Keep the production fingerprints in Greatbow.cs in sync with tested builds.

## Patch format

The gzip stream starts with GB01. Lengths and indexes are little-endian 32-bit integers. Each delta stores the new length, bytewise XOR against a zero-extended donor and a SHA-256 output digest. Zero length means reuse the entire donor. The installer applies the two upstream deltas, adds the project's integrated IPS and third native module, then constructs the resource archives from checked local donors. Existing entries keep their compressed data. Changed entries use zlib streams. Verify the decompressed names, types, order and bytes because compressors can produce different streams.

The English profile limits the forge list to 15 entries in the combined patch. It retains the first 14 stock categories and Greatbow. Source exports omit machine configuration, raw captures, save data and installed game files.
