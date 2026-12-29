# Keep the selected Elm launcher and its stage, runtime and profile checks intact.
param(
    [Parameter(Mandatory=$true)][ValidateSet('Host','Guest')][string]$Seat,
    [switch]$CheckOnly
)
$ErrorActionPreference = 'Stop'
$validateTravelOnly = $CheckOnly.IsPresent
$baseScript = Join-Path $PSScriptRoot 'Start-Field.ps1'
# The field preflight supplies the approved home, save, configuration and runtime.
$travelOptions = @{Hunter=$Seat; Night=$true; LocalCorrection=$true; CheckOnly=$true}
if ((Get-Command -Name $baseScript).Parameters.ContainsKey('Field')) {
    $travelOptions.Field = 'Expedition'
}
. $baseScript @travelOptions
if ($variant -ne 'sync' -or $Hunter -ne $Seat -or $quest -ne 'town' -or !$LocalCorrection) {
    throw 'Unexpected local night profile.'
}
# Keep the imported profile, saves and all inherited preflight checks.
# The paired ground routes and both new terrain archives must ship together.
$modDir = Join-Path $lab 'trek17-field-sync\mods'
$travelArchives = @{
    'arc\stage\m01n\a01.arc' = 'EF46AE5B13CF79381E1C7D48DAC1B44B92F4E6F2E5545C6C825B6478699E6D80'
    'loc\arc\stage\map_com\m01.arc' = '39B35C5FD826834B9D9F07EC08C03AA50DF9D992FA2BF8E79DD6BD1D8581A5C3'
    'loc\arc\quest\q0000303.arc' = 'A4DE07C311F25640F006E9110F96AAF091F4B1383744FC27C2E623A5CF74A083'
    'loc\arc\quest\q0000723.arc' = 'F4CD5E4DC1EB3DB293E663A4FB243862A14360F1454EE2667CC80B8A83DBE402'
    'loc\arc\quest\q0010106.arc' = 'C6BA2FD53B9CF26B382A900B6968E0CC06173D17A5D49C7B8508E288DA1E39F4'
}
$travelRoot = Join-Path $modDir 'Connected Frontier\romfs\nativeNX'
foreach ($archive in $travelArchives.Keys) {
    Assert-FieldBuild (Join-Path $travelRoot $archive) $travelArchives[$archive]
}
if (@(Get-ChildItem -LiteralPath $modDir -File -Recurse -Force).Count -ne $travelArchives.Count) {
    throw 'Unexpected stage files in the ground travel build.'
}
$modules = Join-Path $lab 'trek19-paired-sync\engine_modules'
$travelPins = @{
    'enabled.txt' = '6C720E93666AC56ADE9E8C2F64CD13FB72C32D14A6B42F320E765E1309ADEE58'
    'CircularHUD\CircularHUD.dll' = 'FDCDAC26958FB641598BED85F1BD32E200D8A9C441A2FFDAC6336670C038B66E'
    'CircularHUD\circular.frag' = '2817C4A2E1855A0EBED0FAC8A967339B771EDA553764B1041CA07B41912B9F91'
    'CircularHUD\circular.vert' = 'D29C791D9175A70D06F5FEEEE0CBF209BCED2DFF93F3D40B15D1C647F7364A7F'
    'CircularHUD\textures.comp' = 'C3B7B13E5C3C6978978EFABACFF3E3732BA24F617FDAC4C72F7AA44A02CDF918'
    'CircularHUD\frontier.bin' = '0ADF5C2EAF05A7FD5818B50537FF4FE112D3B063ACD016D715E30A330FD07DA1'
}
foreach ($asset in $travelPins.Keys) {
    Assert-FieldBuild (Join-Path $modules $asset) $travelPins[$asset]
}
if ($validateTravelOnly) { Write-Output "Verified ground travel for $Hunter."; return }
$pidFile = Join-Path $homeDir 'pid.txt'
if ([IO.File]::Exists($pidFile)) {
    $lastGame = Get-Process -Id ([int][IO.File]::ReadAllText($pidFile)) -ErrorAction SilentlyContinue
    if ($lastGame -and $lastGame.ProcessName -eq 'mhgurecomp') { throw 'This profile is already running.' }
}
if (![IO.File]::Exists($config)) {
    [IO.File]::WriteAllLines($config, [string[]]$ini, [Text.UTF8Encoding]::new($false))
}
foreach ($name in 'MHGU_DUMMY','MHGU_CONTROL','MHGU_INPUT','MHGU_SUMMON','MHGU_HUD_TRACE','MHGU_LOG_MOVES','MHGU_AUDIO_GAIN','MHGU_NO_PARTSYNC') {
    [Environment]::SetEnvironmentVariable($name,$null,'Process')
}
$env:MHGU_HOME = $homeDir
$env:MHGU_CONFIG = $config
$env:MHGU_SAVE_DIR = $save
$env:MHGU_DATA_DIR = "$game\data"
$env:MHGU_ENGINE_MODULES_DIR = $modules
$env:MHGU_MODS_DIR = $modDir
$env:MHGU_QUICKHUNT = 'town'
$env:MHGU_START_AREA = $null
$env:MHGU_LDN_SERVER = 'Off'
$env:MHGU_FIELD_PAIR = '1'
$env:MHGU_FIELD_LOCAL = $Hunter.ToLowerInvariant()
Write-Output "Ground travel preview for $Hunter. Use both Ground Travel launchers and the one-star Boot to the Head quest."
$proc = Start-Process -FilePath $exe -WorkingDirectory $homeDir -WindowStyle Normal -PassThru
[IO.File]::WriteAllText($pidFile,$proc.Id.ToString())
