# Keep Windows from idle-sleeping while the pilot GPU queue runs in WSL (no power setting is changed: the request lasts
# only as long as this process; closing the lid still follows the power plan).  Ends when the stop file exists or after
# MaxHours.     powershell -File keep_awake.ps1 -StopFile <path> [-MaxHours 8]
param([Parameter(Mandatory = $true)][string]$StopFile, [double]$MaxHours = 8)
Add-Type -Namespace WP4 -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
$ES_CONTINUOUS = [uint32]2147483648
$ES_SYSTEM_REQUIRED = [uint32]1
[void][WP4.Power]::SetThreadExecutionState($ES_CONTINUOUS -bor $ES_SYSTEM_REQUIRED)
$end = (Get-Date).AddHours($MaxHours)
while ((Get-Date) -lt $end -and -not (Test-Path $StopFile)) { Start-Sleep -Seconds 60 }
[void][WP4.Power]::SetThreadExecutionState($ES_CONTINUOUS)
"keep_awake ended $(Get-Date -Format s): stop file present = $(Test-Path $StopFile)"
