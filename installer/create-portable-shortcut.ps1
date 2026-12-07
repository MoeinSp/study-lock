# Create desktop shortcut for the portable StudyLock folder (no install)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$exe = Join-Path $root "dist\StudyLock\StudyLock.exe"
$ico = Join-Path $PSScriptRoot "assets\studylock.ico"
if (-not (Test-Path -LiteralPath $exe)) {
    Write-Host "StudyLock.exe not found. Build first with build_all.bat"
    exit 1
}

$desktop = [Environment]::GetFolderPath("Desktop")
if (-not $desktop -or -not (Test-Path -LiteralPath $desktop)) {
    $desktop = Join-Path $env:USERPROFILE "Desktop"
}
$lnkPath = Join-Path $desktop "Study Lock (Portable).lnk"

$w = New-Object -ComObject WScript.Shell
$s = $w.CreateShortcut($lnkPath)
$s.TargetPath = (Resolve-Path -LiteralPath $exe).Path
$s.WorkingDirectory = Split-Path -Parent $s.TargetPath
$s.WindowStyle = 1
$s.Description = "Study Lock (portable)"
if (Test-Path -LiteralPath $ico) {
    $s.IconLocation = ((Resolve-Path -LiteralPath $ico).Path) + ",0"
}
$s.Save()
Write-Host "Shortcut created: $lnkPath"
