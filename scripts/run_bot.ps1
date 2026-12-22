$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not (Test-Path -LiteralPath ".env")) {
    throw "Missing .env. Copy .env.example to .env and fill TELEGRAM_BOT_TOKEN and the Telegram ID lists."
}

if (-not (Test-Path -LiteralPath ".venv")) {
    python -m venv .venv
}

& ".\.venv\Scripts\python.exe" -m pip install -e ".[dev]"

while ($true) {
    $startedAt = Get-Date
    Write-Host "[$startedAt] Starting FoodLeague bot..."
    & ".\.venv\Scripts\foodleague-bot.exe"
    $exitCode = $LASTEXITCODE
    $stoppedAt = Get-Date
    Write-Host "[$stoppedAt] Bot stopped with exit code $exitCode. Restarting in 10 seconds..."
    Start-Sleep -Seconds 10
}
