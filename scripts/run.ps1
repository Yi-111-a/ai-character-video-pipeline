# Run the demo pipeline end-to-end (Windows).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = ".\.venv\Scripts\python.exe"
$job = if ($args.Count -ge 1) { $args[0] } else { "demo001" }

& $py -m app doctor
& $py -m app generate --config examples\demo.yaml --job-id $job
& $py -m app verify --job-id $job
Write-Host "`nFinal video: runs\$job\artifacts\final_video.mp4"
