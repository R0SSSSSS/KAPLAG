# Run from a Windows build machine with the .NET SDK, .NET Framework 4.8 and WiX 3.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location -LiteralPath $PSScriptRoot
$version = (Get-Content -Raw -LiteralPath VERSION).Trim()
if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid version' }
$dist = Join-Path (Split-Path -Parent $PSScriptRoot) 'dist'
$bundle = Join-Path $PSScriptRoot 'obj\portable\Kaplag'
New-Item -ItemType Directory -Path $dist, $bundle -Force | Out-Null
$icon = Join-Path $PSScriptRoot 'Kaplag.ico'
# ICO directory + existing 192px PNG, without any image conversions.
$logo = [IO.File]::ReadAllBytes((Join-Path $PSScriptRoot '..\public\assets\kaplag-192.png'))
[byte[]]$header = 0,0,1,0,1,0,192,192,0,0,1,0,32,0
[IO.File]::WriteAllBytes($icon, [byte[]]($header + [BitConverter]::GetBytes([int]$logo.Length) + [BitConverter]::GetBytes([int]22) + $logo))

dotnet build Kaplag.csproj --configuration Release --nologo
if ($LASTEXITCODE) { throw 'Compilation failed' }
$build = Join-Path $PSScriptRoot 'bin\Release\net48'
$files = @('Kaplag.exe', 'Kaplag.exe.config', 'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll')
foreach ($file in $files) { Copy-Item -LiteralPath (Join-Path $build $file) -Destination $bundle -Force }
$assets = Get-Content -LiteralPath 'obj\project.assets.json' -Raw | ConvertFrom-Json -AsHashtable
$package = ($assets.libraries.Keys | Where-Object { $_ -like 'Microsoft.Web.WebView2/*' } | Select-Object -First 1)
$root = $assets.packageFolders.Keys | Select-Object -First 1
$sdk = Join-Path $root $assets.libraries[$package].path
Copy-Item -LiteralPath (Join-Path $sdk 'runtimes\win-x64\native\WebView2Loader.dll') -Destination $bundle -Force
$license = Get-ChildItem -LiteralPath $sdk -File | Where-Object { $_.Name -like 'LICENSE*' } | Select-Object -First 1
if (!$license) { throw 'WebView2 SDK license missing' }
Copy-Item -LiteralPath $license.FullName -Destination (Join-Path $bundle 'WebView2-LICENSE.txt') -Force
Copy-Item -LiteralPath 'README.txt' -Destination $bundle -Force
if ((Get-ChildItem -LiteralPath $bundle -Force).Count -ne 7) { throw 'Unexpected files in portable build' }
Compress-Archive -LiteralPath $bundle -DestinationPath (Join-Path $dist 'Kaplag-Windows-Portable-x64.zip') -Force

$wixBin = Join-Path $env:WIX 'bin'
& (Join-Path $wixBin 'candle.exe') -nologo -arch x64 "-dFiles=$bundle" "-dVersion=$version" -out 'obj\Setup.wixobj' Setup.wxs
if ($LASTEXITCODE) { throw 'WiX compilation failed' }
& (Join-Path $wixBin 'light.exe') -nologo -spdb -out (Join-Path $dist 'Kaplag-Windows-x64.msi') 'obj\Setup.wixobj'
if ($LASTEXITCODE) { throw 'MSI packaging failed' }
