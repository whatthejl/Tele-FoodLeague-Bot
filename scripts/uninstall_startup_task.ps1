$ErrorActionPreference = "Stop"

$taskName = "Tele FoodLeague Bot"
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
Write-Host "Removed Scheduled Task: $taskName"
