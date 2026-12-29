$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

New-Item -ItemType Directory -Force -Path `
    "$PSScriptRoot\build\manager", `
    "$PSScriptRoot\build\spec-manager" | Out-Null

& python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name AppointmentManager `
    --distpath "$PSScriptRoot\dist" `
    --workpath "$PSScriptRoot\build\manager" `
    --specpath "$PSScriptRoot\build\spec-manager" `
    "$PSScriptRoot\desktop_app.py"
if ($LASTEXITCODE -ne 0) { throw 'Failed to build AppointmentManager.exe' }

$obsoleteExecutables = @(
    'AppointmentBot.exe',
    'AppointmentBotSettings.exe',
    'SyncMySQLToSheet.exe'
)
foreach ($name in $obsoleteExecutables) {
    $path = Join-Path "$PSScriptRoot\dist" $name
    if (Test-Path -LiteralPath $path) {
        Remove-Item -LiteralPath $path -Force
    }
}

Copy-Item "$PSScriptRoot\README.md" "$PSScriptRoot\dist\README.md" -Force
Copy-Item "$PSScriptRoot\.env.example" "$PSScriptRoot\dist\.env.example" -Force
Write-Host "Build complete. AppointmentManager.exe is in $PSScriptRoot\dist"
