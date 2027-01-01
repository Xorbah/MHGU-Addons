# SPDX-License-Identifier: GPL-3.0-or-later
param(
    [Parameter(Mandatory=$true)][string]$Output,
    [switch]$Test,
    [switch]$SetupOnly
)
$ErrorActionPreference='Stop'
$Output=[IO.Path]::GetFullPath($Output)
if(Test-Path -LiteralPath $Output){throw 'Choose a fresh output folder.'}
$null=New-Item -ItemType Directory -Path $Output
$csc="$env:windir\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$code=@("$PSScriptRoot\Greatbow.cs","$PSScriptRoot\HunterImport.cs")
$flags=@('/nologo','/optimize+','/platform:x64','/r:System.IO.Compression.dll','/r:System.Windows.Forms.dll')
if($Test){
    $checks=Join-Path $Output 'HunterImportTests.exe'
    & $csc @flags /main:HunterImportTests "/out:$checks" @code "$PSScriptRoot\HunterImportTests.cs"
    if($LASTEXITCODE){throw 'Could not compile migration tests.'}
    & $checks
    if($LASTEXITCODE){throw 'Migration tests failed.'}
}
$dest=$Output
if(!$SetupOnly){
    $dest=Join-Path $Output 'Greatbow Hunter Import'
    $null=New-Item -ItemType Directory -Path $dest
}
& $csc @flags /main:HunterImport "/out:$dest\Import Hunters.exe" @code
if($LASTEXITCODE){throw 'Could not compile the importer.'}
Copy-Item -LiteralPath "$PSScriptRoot\MIGRATION.md" -Destination $dest
if($SetupOnly){return}
$project=Split-Path $PSScriptRoot -Parent
Copy-Item -LiteralPath "$project\LICENSE","$project\THIRD_PARTY_NOTICES.md" -Destination $dest
$src=New-Item -ItemType Directory -Path "$dest\source\release" -Force
Copy-Item -LiteralPath ($code+@("$PSScriptRoot\HunterImportTests.cs",$PSCommandPath,"$PSScriptRoot\MIGRATION.md")) -Destination $src.FullName
Copy-Item -LiteralPath "$project\LICENSE","$project\THIRD_PARTY_NOTICES.md" -Destination "$dest\source"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$name='Greatbow-v1.0.0-rc.1-Hunter-Import-win64.zip'
$zip=Join-Path $Output $name
[IO.Compression.ZipFile]::CreateFromDirectory($dest,$zip,[IO.Compression.CompressionLevel]::Optimal,$true)
$sum=(Get-FileHash -LiteralPath $zip).Hash.ToLowerInvariant()
[IO.File]::WriteAllText("$zip.sha256","$sum  $name"+[char]10,[Text.Encoding]::ASCII)
Write-Output "$zip  $sum"
