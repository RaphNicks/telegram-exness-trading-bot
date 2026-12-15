$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$state = if ($env:BOT_STATE_DIR) { $env:BOT_STATE_DIR } else { 'var' }
New-Item -ItemType Directory -Force -Path $state | Out-Null
Set-Content -LiteralPath (Join-Path $state 'stop.request') -Value 'Graceful stop requested' -Encoding ASCII
Write-Host 'Stop requested; wait for the foreground process to exit. Network/broker calls can delay shutdown.'
Write-Host 'This does not close positions or certify that a process has already stopped.'
