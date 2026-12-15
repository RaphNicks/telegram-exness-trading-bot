# Developer/supervised integration setup only; never starts trading.
$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
if ($env:OS -ne 'Windows_NT') { throw 'The official MT5 integration requires Windows.' }
& py -3.11 -c "import struct; assert struct.calcsize('P') == 8, '64-bit Python required'"
if ($LASTEXITCODE -ne 0) { throw '64-bit Python 3.11 is required.' }
if (!(Test-Path '.venv\Scripts\python.exe')) {
    & py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Virtual environment creation failed.' }
}
& .\.venv\Scripts\python.exe -m pip install -e '.[mt5]'
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed; no application was started.' }
& .\.venv\Scripts\python.exe -m exness_bot.cli check
exit $LASTEXITCODE
