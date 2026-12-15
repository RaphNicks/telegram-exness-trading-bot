$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if (!(Test-Path '.venv\Scripts\python.exe')) { throw 'Deployment environment not prepared. See docs/INSTALLATION.md.' }
# Foreground process; Ctrl+C performs graceful shutdown. No secrets in command line.
& .\.venv\Scripts\python.exe -m exness_bot.cli run
exit $LASTEXITCODE
