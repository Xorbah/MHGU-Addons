param(
    [ValidateSet('Solo','Host','Guest','Kira','Rook')][string]$Hunter = 'Solo',
    [switch]$Harvest,
    [switch]$Night,
    [switch]$LocalCorrection,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$dev = if ($env:MHGU_DEV) { $env:MHGU_DEV } else { Join-Path (Split-Path $PSScriptRoot -Parent) '.local' }
$game = if ($env:MHGU_GAME) { $env:MHGU_GAME } else { Join-Path $dev 'MHGURecomp' }
$runtime = Join-Path $game 'MinegardeRuntime'
$exe = Join-Path $runtime 'mhgurecomp.exe'
$lab = Join-Path $dev 'work\connected-field-0222'
$light = if ($Night) { 'n' } else { 'd' }
if ($LocalCorrection -and (-not $Night -or $Hunter -notin 'Host','Guest')) { throw 'Local correction is for the same-PC night pair only.' }
if ($Night -and ($Hunter -notin 'Solo','Host','Guest')) { throw 'Night quests use the solo, host or guest Expedition profile.' }
if ($Harvest -and ($Hunter -ne 'Solo')) { throw 'Use the village Harvest Tour with a solo expedition.' }
$assets = if ($Night) { Join-Path $lab 'frontier-night' } else { Join-Path $lab 'frontier' }
$homeDir = $assets
# Thicket softens Area 6 grass and updates the paired night trial.
$variant = if ($LocalCorrection) { 'sync' } elseif ($Night) { 'night' } else { 'day' }
$modDir = Join-Path $lab "cedar-field-$variant\mods"
$modName = 'Connected Frontier'
$slot = 'm01'
$huntId = if ($Night) { '303' } else { '206' }
$tourId = if ($Night) { '723' } else { '201' }
$quest = if ($Harvest) { $tourId } else { $huntId }
if ($Hunter -ne 'Solo') {
    $homeDir = $assets + '-' + $Hunter.ToLowerInvariant()
    $quest = if ($Night) { '10106' } else { '10101' }
}
$questDir = Join-Path $modDir "$modName\romfs\nativeNX\loc\arc\quest"
$questFile = Join-Path $questDir ('q{0:D7}.arc' -f [int]$quest)
if (![IO.File]::Exists($questFile)) { throw "Missing expedition quest $questFile" }
# Hub clients always use the town board to negotiate the actual departure.
if ($Hunter -ne 'Solo') { $quest = 'town' }
$firstRoom = $null  # Enter through the native quest setup to initialize wildlife.
$archive = 'a01.arc'
foreach ($required in "$assets\engine_modules\CircularHUD\circular.frag","$assets\routes.json","$assets\stream.json","$assets\engine_modules\CircularHUD\frontier.bin") {
    if (![IO.File]::Exists($required)) { throw "Incomplete expedition at $required" }
}
$save = Join-Path $homeDir 'save'
$config = Join-Path $homeDir 'mhgurecomp.ini'
$modules = if ($variant -eq 'sync') { Join-Path $lab 'elm-paired-sync\engine_modules' } else { Join-Path $lab "verdant-view-$variant\engine_modules" }
$stage = Join-Path $modDir "$modName\romfs\nativeNX"
function Assert-FieldBuild([string]$Path,[string]$Expected) {
    $hash = [Security.Cryptography.SHA256]::Create()
    $file = [IO.File]::OpenRead($Path)
    try { $actual = [BitConverter]::ToString($hash.ComputeHash($file)).Replace('-','') }
    finally { $file.Dispose(); $hash.Dispose() }
    if ($actual -ne $Expected) { throw "This trial targets MHGU Recomp 0.22.2. Unexpected build at $Path." }
}
Assert-FieldBuild $exe 'E7E35B18BFE4B3CDE4893ABC37E05C3010D3921AFFBB5425AD35780C0B9C2FA0'
Assert-FieldBuild "$runtime\mhgugame.dll" '8AB6BB739EE7A621B34341A2097A2D1E92C01A2AF943C33AEBB8B3E9D2CEFFAA'
Assert-FieldBuild "$game\data\exefs\main" 'B3935415499549ADAF4C0E89822831DAA175CFD456A7990791C79BE3997645EF'
foreach ($item in $config,"$save\save_0\system","$modules\enabled.txt","$modules\CircularHUD\CircularHUD.dll","$stage\arc\stage\$($slot)$light\$archive","$stage\loc\arc\stage\map_com\$slot.arc") {
    if (![IO.File]::Exists($item)) { throw "Missing trial file $item" }
}
foreach ($dir in $homeDir,$save,"$save\save_0") {
    if ([IO.File]::GetAttributes($dir) -band [IO.FileAttributes]::ReparsePoint) { throw "Use a separate, local trial folder for $dir." }
}
$expectedStage = @{
    day = '7B19B824D4D309505C90FA8FFF2D7F6C678DF590B67C41E6E912D5CA939B08D5'
    night = '1D9E52FAA0DC1C8CB6FB512EFCA120E5A25C9F497C7857F9DD19BA38912696C1'
    sync = '19F3D4BDF3062F1F7296B7DC0CDEE1E0C737414BE0C467488DE0DE916EF42931'
}
Assert-FieldBuild "$stage\arc\stage\m01$light\a01.arc" $expectedStage[$variant]
Assert-FieldBuild "$stage\loc\arc\stage\map_com\m01.arc" 'FD20893E618A3961876D8A1F6C4ECB7E415331DDD8088B454FA2DDA1304FA6BB'
$expectedView = @{
    day = 'A0DF059FF5E631A2AB8B93E722D7FD0B8C5990C9A8D07B184F8CAEB52EF27100'
    night = '84885F54369BCE7C574663CD040158597AAC67A2E7C14BCDCB7D61E121AD5E19'
    sync = 'F02F47BC0922FD0B7FD24F9C89FB973E68DF485AE07976A7FE0EDA1332B22E0E'
}
Assert-FieldBuild "$modules\CircularHUD\CircularHUD.dll" $expectedView[$variant]
if ($LocalCorrection) {
    foreach ($file in 'circular.frag','circular.vert','textures.comp','frontier.bin') {
        if (![IO.File]::Exists("$modules\CircularHUD\$file")) { throw "Incomplete trial HUD at $modules" }
    }
    # Keep the successful trial's cap separate from both standard profiles.
    $trialConfig = Join-Path $homeDir 'night-local-30.ini'
    if ([IO.File]::Exists($trialConfig)) {
        $config = $trialConfig
        $ini = [IO.File]::ReadAllLines($config)
    } else {
        $ini = [IO.File]::ReadAllLines($config) -replace '^\s*FPS\s*=\s*\d+\s*$','FPS = 30'
        $config = $trialConfig
    }
    $caps = @($ini -match '^\s*FPS\s*=')
    if ($caps.Count -ne 1 -or $caps[0].Trim() -ne 'FPS = 30') { throw "The local correction trial expects FPS = 30 in $config." }
} else {
    $ini = [IO.File]::ReadAllLines($config)
}
$locations = @($ini -match '^\s*SaveLocation\s*=')
$servers = @($ini -match '^\s*Server\s*=')
if ($locations.Count -ne 1 -or ($locations[0].Split('=',2)[1].Trim().Replace('/','\') -ne $save) -or
    $servers.Count -ne 1 -or $servers[0] -notmatch '^\s*Server\s*=\s*Off\s*$') {
    throw "The local save or offline configuration changed in $config."
}
if ($Hunter -ne 'Solo') {
    $port = @{ Host = 40972; Guest = 40973; Kira = 40974; Rook = 40975 }[$Hunter]
    $joinPort = 40972
    if ($Night) { $port += 4; $joinPort += 4 }
    foreach ($setting in @("Port = $port","Join = 127.0.0.1:$joinPort",'RyuServe = Off','RyuHost =','RyuServers =')) {
        $key = $setting.Split('=')[0].Trim()
        $lines = @($ini -match "^\s*$key\s*=")
        if ($lines.Count -ne 1 -or $lines[0].Trim() -ne $setting) { throw "Check $key in $config before local play." }
    }
}
$details = [IO.File]::ReadAllText("$assets\stream.json") | ConvertFrom-Json
if ([IO.FileInfo]::new("$modules\CircularHUD\frontier.bin").Length -ne $details.sidecar_bytes) {
    throw 'The expedition texture file is incomplete.'
}
[Environment]::SetEnvironmentVariable('MHGU_KILL_AFTER',$null,'Process')
[Environment]::SetEnvironmentVariable('MHGU_FORCE_EVENT',$null,'Process')
if ($CheckOnly) { Write-Output "Expedition ($Hunter, $quest) files, runtime and isolated save verified."; return }
$pidFile = Join-Path $homeDir 'pid.txt'
if ([IO.File]::Exists($pidFile)) {
    $lastGame = Get-Process -Id ([int][IO.File]::ReadAllText($pidFile)) -ErrorAction SilentlyContinue
    if ($lastGame -and $lastGame.ProcessName -eq 'mhgurecomp') { throw 'This trial is already running.' }
}
[Environment]::SetEnvironmentVariable('MHGU_NO_PARTSYNC',$null,'Process')
if ($LocalCorrection -and -not [IO.File]::Exists($config)) {
    [IO.File]::WriteAllLines($config, [string[]]$ini, [Text.UTF8Encoding]::new($false))
}
$env:MHGU_HOME = $homeDir
$env:MHGU_CONFIG = $config
$env:MHGU_SAVE_DIR = $save
$env:MHGU_DATA_DIR = "$game\data"
$env:MHGU_ENGINE_MODULES_DIR = $modules
$env:MHGU_MODS_DIR = $modDir
$env:MHGU_QUICKHUNT = $quest
$env:MHGU_START_AREA = $firstRoom
$env:MHGU_LDN_SERVER = 'Off'
[Environment]::SetEnvironmentVariable('MHGU_FIELD_PAIR',$null,'Process')
[Environment]::SetEnvironmentVariable('MHGU_FIELD_LOCAL',$null,'Process')
if ($Night -and $Hunter -in 'Host','Guest') {
    $env:MHGU_FIELD_PAIR = '1'
    if ($LocalCorrection) { $env:MHGU_FIELD_LOCAL = $Hunter.ToLowerInvariant() }
}
foreach ($name in 'MHGU_DUMMY','MHGU_CONTROL','MHGU_INPUT','MHGU_SUMMON','MHGU_HUD_TRACE','MHGU_LOG_MOVES','MHGU_AUDIO_GAIN') {
    [Environment]::SetEnvironmentVariable($name,$null,'Process')
}
if ($Hunter -eq 'Solo') {
    Write-Output 'Offline field trial. Allow automatic quest departure. Close the game window to finish.'
} elseif ($Night) {
    Write-Output "Local night $Hunter. In Local Play use the one-star Boot to the Head hunt only."
} else {
    Write-Output "Local $Hunter trial. In Local Play use the one-star Jurassic Frontier Harvest Tour only."
}
$proc = Start-Process -FilePath $exe -WorkingDirectory $homeDir -WindowStyle Normal -PassThru
[IO.File]::WriteAllText($pidFile,$proc.Id.ToString())
