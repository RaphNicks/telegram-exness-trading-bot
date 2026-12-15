# Dot-source this script in the intended PowerShell session. No secrets are written to disk.
param([switch]$Telegram)
$ErrorActionPreference = 'Stop'
$loginText = Read-Host 'Expected DEMO MT5 login (private; do not post it)'
$number = [long]0
if (![long]::TryParse($loginText, [ref]$number) -or $number -le 0) { throw 'A positive numeric demo login is required.' }
$env:MT5_EXPECTED_LOGIN = $number.ToString()
$env:MT5_EXPECTED_SERVER = (Read-Host 'Exact expected DEMO server from your account details').Trim()
if (!$env:MT5_EXPECTED_SERVER) { throw 'Server is required.' }
$env:MT5_TERMINAL_PATH = (Read-Host 'Optional full terminal64.exe path (Enter to auto-detect)').Trim().Trim('"')
$env:BOT_LIVE_TRADING = 'false'
if ($Telegram) {
    $ownerText = Read-Host 'Your authorized Telegram numeric user ID'
    $owner = [long]0
    if (![long]::TryParse($ownerText, [ref]$owner) -or $owner -le 0) { throw 'A positive numeric owner ID is required.' }
    $env:TELEGRAM_OWNER_ID = $owner.ToString()
    $secret = Read-Host 'Private Telegram bot token (hidden)' -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
    try { $env:TELEGRAM_BOT_TOKEN = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}
Write-Host 'Private process environment configured. No connection or trade request was sent.'
