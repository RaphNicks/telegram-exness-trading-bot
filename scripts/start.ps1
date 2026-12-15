$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Test-Path '.venv\Scripts\python.exe')) { throw 'Environment not prepared. See docs/INSTALLATION.md.' }
$state = if ($env:BOT_STATE_DIR) { $env:BOT_STATE_DIR } else { 'var' }
# Explicit foreground start clears a prior graceful stop request, not any safety latch.
$marker = Join-Path $state 'stop.request'
if (Test-Path $marker) { Remove-Item -LiteralPath $marker }
& .\.venv\Scripts\python.exe -m exness_bot.cli run
exit $LASTEXITCODE
