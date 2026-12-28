# Every check CI runs that needs no extra services. From the project folder: .\scripts\check.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$bin = Join-Path $root ".venv\Scripts"

function Invoke-Step($name, [scriptblock]$command) {
    Write-Host "== $name"
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$name failed" }
}

Push-Location $root
try {
    Invoke-Step "ruff" { & "$bin\ruff.exe" check . }
    Invoke-Step "format" { & "$bin\ruff.exe" format --check . }
    Invoke-Step "sqlfluff" { & "$bin\sqlfluff.exe" lint backend/sql }
    Invoke-Step "pytest" { & "$bin\python.exe" -m pytest --cov }
    Set-Location frontend
    Invoke-Step "biome" { npm run lint }
    Invoke-Step "vitest" { npm run coverage }
    Invoke-Step "build" { npm run build }
}
finally {
    Pop-Location
}
