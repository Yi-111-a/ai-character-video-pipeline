# One-shot, repeatable installer (Windows). Safe to re-run; does not touch your
# global Python or an existing ComfyUI. SPEC.md s.5.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "== AI Character Video Pipeline installer ==" -ForegroundColor Cyan

# 1) venv (local, isolated)
if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv ..."
    python -m venv .venv
}
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -q -U pip
& $py -m pip install -q -r requirements.txt
Write-Host "Python deps installed." -ForegroundColor Green

# 2) ffmpeg/ffprobe (static) into tools\  (idempotent)
New-Item -ItemType Directory -Force tools | Out-Null
if (-not (Test-Path "tools\ffprobe.exe")) {
    Write-Host "Fetching static ffmpeg ..."
    $zip = "tools\ffmpeg.zip"
    Invoke-WebRequest -Uri "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile $zip
    Expand-Archive -Path $zip -DestinationPath tools -Force
    $bin = Get-ChildItem -Path tools -Recurse -Directory -Filter bin | Select-Object -First 1
    Copy-Item "$($bin.FullName)\ffmpeg.exe","$($bin.FullName)\ffprobe.exe" tools -Force
    Remove-Item $zip -Force
    Get-ChildItem tools -Directory -Filter "ffmpeg-*" | Remove-Item -Recurse -Force
}
Write-Host "ffmpeg ready in tools\." -ForegroundColor Green

# 3) Blender check
$blender = $env:BLENDER
if (-not $blender -or -not (Test-Path $blender)) {
    $blender = (Get-Command blender -ErrorAction SilentlyContinue).Source
}
if (-not $blender) {
    foreach ($c in @(
        "C:\tmp\blender-4.5.10-portable\blender-4.5.10-windows-x64\blender.exe",
        "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe")) {
        if (Test-Path $c) { $blender = $c; break }
    }
}
if ($blender) {
    Write-Host "Blender found: $blender" -ForegroundColor Green
} else {
    Write-Host "Blender NOT found. Install Blender 4.5 LTS and set `$env:BLENDER, or download the portable build." -ForegroundColor Yellow
}

Write-Host "`nDone. Next:" -ForegroundColor Cyan
Write-Host "  .\.venv\Scripts\python.exe -m app doctor"
Write-Host "  .\scripts\run.ps1"
