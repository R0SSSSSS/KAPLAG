# Reserved for a fresh, disposable Windows CI runner. Never replace an existing install.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Use a disposable GitHub-hosted runner' }
$dist = Join-Path $PSScriptRoot '..\dist'
$folder = Join-Path $env:LOCALAPPDATA 'Kaplag Desktop'
$msi = (Resolve-Path (Join-Path $dist 'Kaplag-Windows-x64.msi')).Path
if (Test-Path -LiteralPath $folder) { throw 'Kaplag already installed' }
function Test-KaplagWindow([string] $Exe) {
    $output = Join-Path $env:RUNNER_TEMP 'kaplag-ui-check.txt'
    Write-Host "Launching $Exe"
    $p = Start-Process -FilePath $Exe -ArgumentList '--smoke-test' -WindowStyle Hidden -PassThru -RedirectStandardOutput $output
    if (!$p.WaitForExit(60000)) {
        Write-Host "Window status: $($p.MainWindowTitle) $($p.Responding)"
        $p.Kill()
        Get-Content -LiteralPath $output
        throw 'Window check timed out'
    }
    Get-Content -LiteralPath $output
    if ($p.ExitCode -ne 0) { throw "App returned $($p.ExitCode). Codes 20, 21 and 22 cover startup, login and admin redirect." }
    Write-Host "Verified homepage, login and protected admin redirect in $Exe"
}

$ev = Get-ChildItem -Path 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\*', 'HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\*' -ErrorAction SilentlyContinue |
    Get-ItemProperty -ErrorAction SilentlyContinue | Where-Object { $_.PSObject.Properties['name'] -and $_.name -like '*WebView*' }
if (!$ev) {
    $bootstrap = Join-Path $env:RUNNER_TEMP 'WebView2Setup.exe'
    Invoke-WebRequest -Uri 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $bootstrap
    $sig = Get-AuthenticodeSignature -FilePath $bootstrap
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notlike '*O=Microsoft Corporation,*') { throw 'Unexpected WebView2 installer publisher' }
    $runtime = Start-Process -FilePath $bootstrap -ArgumentList '/silent /install' -WindowStyle Hidden -Wait -PassThru
    Write-Host "WebView2 bootstrapper returned $($runtime.ExitCode)"
}
$testPath = Join-Path $env:RUNNER_TEMP 'Portable Test'
Expand-Archive -LiteralPath (Join-Path $dist 'Kaplag-Windows-Portable-x64.zip') -DestinationPath $testPath
Test-KaplagWindow (Join-Path $testPath 'Kaplag\Kaplag.exe')
$install = Start-Process -FilePath msiexec.exe -ArgumentList "/i ""$msi"" /qn /norestart /l*v install.log" -WindowStyle Hidden -PassThru -Wait
if ($install.ExitCode -ne 0) {
    Get-Content -LiteralPath 'install.log' | Select-String 'Return value 3' -Context 5,0
    throw "MSI install code $($install.ExitCode)"
}
try {
    foreach ($file in Get-ChildItem -LiteralPath (Join-Path $testPath 'Kaplag') -File) {
        $installedFile = Join-Path $folder $file.Name
        if ((Get-FileHash -LiteralPath $installedFile).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
            throw "Installed file differs: $($file.Name)"
        }
    }
    Write-Host 'Verified the MSI installed identical binaries'
    Test-KaplagWindow (Join-Path $folder 'Kaplag.exe')
    $menu = [Environment]::GetFolderPath('Programs')
    if (!(Test-Path -LiteralPath (Join-Path $menu 'Kaplag.lnk'))) { throw 'Start menu shortcut missing' }
} finally {
    $remove = Start-Process -FilePath msiexec.exe -ArgumentList "/x ""$msi"" /qn /norestart" -WindowStyle Hidden -PassThru -Wait
    if ($remove.ExitCode -ne 0 -or (Test-Path -LiteralPath (Join-Path $folder 'Kaplag.exe'))) { throw 'MSI removal failed' }
    Write-Host 'Verified per-user install and removal'
}
