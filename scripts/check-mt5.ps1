$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
& .\.venv\Scripts\python.exe -m exness_bot.cli mt5-check
exit $LASTEXITCODE
