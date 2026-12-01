param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^wss?://.+/ws$')]
    [string]$ServerUrl,
    [string]$HookCommand = "",
    [string]$Token = ""
)

$ErrorActionPreference = "Stop"
$listener = Get-Command "lan-pulse-listen" -ErrorAction SilentlyContinue
if (-not $listener) {
    throw "lan-pulse-listen was not found. Activate/install the project's virtual environment first."
}

[Environment]::SetEnvironmentVariable("LAN_PULSE_URL", $ServerUrl, "User")
if ($HookCommand) {
    [Environment]::SetEnvironmentVariable("LAN_PULSE_NOTIFY_COMMAND", $HookCommand, "User")
} else {
    [Environment]::SetEnvironmentVariable("LAN_PULSE_NOTIFY_COMMAND", $null, "User")
}
if ($Token) {
    [Environment]::SetEnvironmentVariable("LAN_PULSE_TOKEN", $Token, "User")
} else {
    [Environment]::SetEnvironmentVariable("LAN_PULSE_TOKEN", $null, "User")
}

$action = New-ScheduledTaskAction -Execute $listener.Source
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Days 0) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "LAN Pulse Agent Listener" -Action $action -Trigger $trigger -Settings $settings -Description "Keeps the LAN Pulse agent event listener connected" -Force | Out-Null
Start-ScheduledTask -TaskName "LAN Pulse Agent Listener"
Write-Host "LAN Pulse listener installed and started. It will start at each user logon."
Write-Host "Inspect with: Get-ScheduledTask -TaskName 'LAN Pulse Agent Listener'"
