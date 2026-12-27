# Launch a dedicated module list with the normal Minegarde profile.
[CmdletBinding()]
param(
    [string]$GameRoot = $env:MHGU_GAME,
    [string]$ModsDirectory = $env:MHGU_MODS_DIR,
    [switch]$CheckOnly,
    [switch]$HorizontalItems,
    [switch]$LocalMeters,
    [switch]$HideStatus,
    [switch]$HideDamage
)
$ErrorActionPreference = 'Stop'

function Get-HudDirectory([string]$Path) {
    $dir = Get-Item -LiteralPath $Path
    if ($dir -isnot [IO.DirectoryInfo]) { throw "Expected a directory at $Path" }
    return $dir.FullName
}

function Assert-HudFile([string]$Path, [string]$Expected) {
    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash
    if ($actual -ne $Expected) {
        throw "Unsupported build at $Path. This HUD requires the verified Minegarde 0.22.2 runtime and English MHGU 1.4.0."
    }
}

if ([string]::IsNullOrWhiteSpace($GameRoot)) {
    throw 'Specify -GameRoot or set MHGU_GAME to the directory containing MinegardeRuntime and data.'
}
$root = Get-HudDirectory $GameRoot
if ([string]::IsNullOrWhiteSpace($ModsDirectory)) { $ModsDirectory = Join-Path $root 'mods' }
$mods = Get-HudDirectory $ModsDirectory
$runtime = Join-Path $root 'MinegardeRuntime'
$exe = Join-Path $runtime 'mhgurecomp.exe'
$config = Join-Path $root 'mhgurecomp.ini'
$modules = Join-Path $PSScriptRoot 'PartyModules'
$hud = Join-Path $modules 'CircularHUD'

if (![IO.File]::Exists($config)) { throw "Missing Minegarde configuration at $config" }
if ([IO.File]::ReadAllText((Join-Path $modules 'enabled.txt')).Trim() -cne 'CircularHUD') {
    throw 'The standalone module list must contain only CircularHUD.'
}
$binary = Join-Path $hud 'CircularHUD.dll'
if (![IO.File]::Exists($binary)) { throw 'Missing CircularHUD.dll. Run bash build.sh in the CircularHUD folder first.' }
$bytes = [IO.File]::ReadAllBytes($binary)
if ($bytes.Length -lt 64 -or [BitConverter]::ToUInt16($bytes, 0) -ne 0x5a4d) { throw "Invalid DLL at $binary" }
$pe = [BitConverter]::ToInt32($bytes, 60)
if ($pe -lt 64 -or $pe -gt $bytes.Length - 26 -or
    [BitConverter]::ToUInt32($bytes, $pe) -ne 0x4550 -or
    [BitConverter]::ToUInt16($bytes, $pe + 4) -ne 0x8664 -or
    !([BitConverter]::ToUInt16($bytes, $pe + 22) -band 0x2000) -or
    [BitConverter]::ToUInt16($bytes, $pe + 24) -ne 0x20b) {
    throw "Expected a Windows x64 DLL at $binary"
}
# These bounds match the source buffers in hud.c and textures.h.
$limits = @{ 'circular.vert' = 8192; 'circular.frag' = 24576; 'textures.comp' = 8192 }
foreach ($name in $limits.Keys) {
    $shader = [IO.File]::ReadAllBytes((Join-Path $hud $name))
    if (!$shader.Length -or $shader.Length -ge $limits[$name] -or $shader -contains 0) {
        throw "Invalid shader source in $name"
    }
}
Assert-HudFile $exe 'E7E35B18BFE4B3CDE4893ABC37E05C3010D3921AFFBB5425AD35780C0B9C2FA0'
Assert-HudFile (Join-Path $runtime 'mhgugame.dll') '8AB6BB739EE7A621B34341A2097A2D1E92C01A2AF943C33AEBB8B3E9D2CEFFAA'
Assert-HudFile (Join-Path $root 'data\exefs\main') 'B3935415499549ADAF4C0E89822831DAA175CFD456A7990791C79BE3997645EF'
if ($CheckOnly) {
    Write-Output 'Minegarde build, module list, x64 DLL header and shader files verified. No game launched.'
    return
}

# Configure only the child process. The calling shell keeps its existing settings.
$start = [Diagnostics.ProcessStartInfo]::new()
$start.FileName = $exe
$start.WorkingDirectory = $root
$start.UseShellExecute = $false
$variables = $start.EnvironmentVariables
foreach ($key in 'MHGU_SAVE_DIR','MHGU_QUICKHUNT','MHGU_CONTROL','MHGU_SUMMON','MHGU_DUMMY',
    'MHGU_START_AREA','MHGU_INPUT','MHGU_HUD_TRACE','MHGU_FIELD_PAIR','MHGU_FIELD_LOCAL',
    'MHGU_KILL_AFTER','MHGU_FORCE_EVENT') {
    $variables.Remove($key)
}
$variables['MHGU_HOME'] = $root
$variables['MHGU_DATA_DIR'] = Join-Path $root 'data'
$variables['MHGU_MODS_DIR'] = $mods
$variables['MHGU_ENGINE_MODULES_DIR'] = $modules
$variables['MHGU_CONFIG'] = $config
$options = @{
    MHGU_HORIZONTAL_ITEMS = $HorizontalItems
    MHGU_HUD_LOCAL_ONLY = $LocalMeters
    MHGU_HIDE_STATUS = $HideStatus
    MHGU_HIDE_DAMAGE = $HideDamage
}
foreach ($key in $options.Keys) {
    if ($options[$key]) { $variables[$key] = '1' } else { $variables.Remove($key) }
}
[void][Diagnostics.Process]::Start($start)
