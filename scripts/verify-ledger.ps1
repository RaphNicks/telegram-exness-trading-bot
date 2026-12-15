# Real demo reads only. Does not install dependencies or request a Telegram token.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$python = Join-Path $PWD '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Prepare the reviewed Windows environment first.' }
Write-Host 'First actual read-only observation:'
& $python -m exness_bot.cli reconcile-check
if ($LASTEXITCODE -ne 0) { throw 'First observation failed. No second observation performed.' }
Write-Host 'Second actual read-only observation in a new process (restart persistence check):'
& $python -m exness_bot.cli reconcile-check
if ($LASTEXITCODE -ne 0) { throw 'Second observation failed. Check private terminal/ledger state.' }
Write-Host 'Read-only observations finished. This is not execution or recovery certification.'
