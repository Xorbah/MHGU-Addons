# SPDX-License-Identifier: GPL-3.0-or-later
# Build from a verified development profile and the pinned upstream ZIPs.
param(
    [Parameter(Mandatory=$true)][string]$Profile,
    [Parameter(Mandatory=$true)][string]$Dependencies,
    [Parameter(Mandatory=$true)][string]$Output,
    [string]$Python='python'
)
$ErrorActionPreference='Stop'
$source=Split-Path $PSScriptRoot -Parent
$Output=[IO.Path]::GetFullPath($Output)
if(Test-Path -LiteralPath $Output){throw 'Choose a fresh output folder.'}
$null=New-Item -ItemType Directory -Path $Output
$setup=Join-Path $Output 'Greatbow-Setup'
$null=New-Item -ItemType Directory -Path $setup
$patch=Join-Path $setup 'Greatbow.patch.gz'
& $Python "$PSScriptRoot\build_delta.py" $Profile $Dependencies $patch
if($LASTEXITCODE -ne 0){throw 'Delta build failed.'}
$installer=Join-Path $setup 'Install Greatbow.exe'
$csc="$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /optimize+ /platform:x64 /r:System.IO.Compression.dll /r:System.Windows.Forms.dll "/out:$installer" "$PSScriptRoot\Greatbow.cs"
if($LASTEXITCODE -ne 0){throw 'Compiler failed.'}
& "$PSScriptRoot\build-migration.ps1" -Output "$setup\Hunter Import" -SetupOnly
$module=Join-Path $setup 'GreatbowFeedback'
$null=New-Item -ItemType Directory -Path $module
$code=Get-Content -LiteralPath "$PSScriptRoot\Greatbow.cs" -Raw
foreach($name in 'feedback.frag','feedback.vert','GreatbowFeedback.dll'){
    $file=Join-Path $Profile "engine_modules\GreatbowFeedback\$name"
    Copy-Item -LiteralPath $file -Destination $module
    $hash=(Get-FileHash -LiteralPath "$module\$name").Hash.ToLowerInvariant()
    if(!$code.Contains($hash)){throw "Unrecognized file $name"}
}
if(!$code.Contains((Get-FileHash -LiteralPath $patch).Hash.ToLowerInvariant())){throw 'Unexpected patch hash.'}
Copy-Item -LiteralPath "$PSScriptRoot\INSTALL.txt","$source\LICENSE","$source\THIRD_PARTY_NOTICES.md" -Destination $setup
Copy-Item -LiteralPath "$source\docs" -Destination $setup -Recurse
$src=Join-Path $setup 'source'
$null=New-Item -ItemType Directory -Path $src
# Export tracked files only. Commit all changes before packaging.
& git -C $source diff --quiet HEAD -- .
if($LASTEXITCODE -ne 0){throw 'Commit source changes before packaging.'}
foreach($name in (& git -C $source ls-files -- .)){
    $dst=Join-Path $src $name
    $null=New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent)
    Copy-Item -LiteralPath (Join-Path $source $name) -Destination $dst
}
if(!(Test-Path -LiteralPath "$src\release\Greatbow.cs")){throw 'Missing installer source.'}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip=Join-Path $Output 'Greatbow-v1.0.0-rc.1-win64.zip'
[IO.Compression.ZipFile]::CreateFromDirectory($setup,$zip,[IO.Compression.CompressionLevel]::Optimal,$true)
$sum=(Get-FileHash -LiteralPath $zip).Hash.ToLowerInvariant()
[IO.File]::WriteAllText("$zip.sha256","$sum  $([IO.Path]::GetFileName($zip))"+[char]10,[Text.Encoding]::ASCII)
Write-Output "$zip  $sum"
