# Register the CrossBorder Careers harvest to run every 3 days at 09:00.
# Run this once in PowerShell:  powershell -ExecutionPolicy Bypass -File .\setup_windows_task.ps1
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Bat = Join-Path $Root "run_monitor.bat"
if (-not (Test-Path $Bat)) {
    throw "run_monitor.bat not found next to this script: $Bat"
}

$TaskName = "CrossBorder Careers Harvest"
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$Bat`"" -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At "09:00" -DaysInterval 3
$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2)

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Harvest Korean job sources, diff new jobs, and refresh the portal every 3 days." `
    -Force | Out-Null

Write-Host "Registered task '$TaskName' (every 3 days at 09:00)."
Write-Host "Check it with:  Get-ScheduledTask -TaskName '$TaskName'"
Write-Host "Run now with:   Start-ScheduledTask -TaskName '$TaskName'"
