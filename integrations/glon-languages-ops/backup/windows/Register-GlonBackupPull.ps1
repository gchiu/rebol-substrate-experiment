<#
.SYNOPSIS
  GL-LANG-OPS-JAN27: one-time setup of the backup pull on Graham's Windows computer.

.DESCRIPTION
  1. Creates the backup folder with access for the current user only.
  2. Creates a dedicated SSH key (no passphrase, so the scheduled task can run
     unattended; the key is usable only for the restricted backup command
     on the server and is readable only by this user).
  3. Prints the single line to add to ~/.ssh/authorized_keys on the VPS.
  4. Registers a scheduled task: at logon and daily at 09:00, and as soon as
     possible after a missed start (StartWhenAvailable).
  Run in PowerShell as Graham (not elevated):
    powershell -ExecutionPolicy Bypass -File .\Register-GlonBackupPull.ps1
#>
param(
  [string]$Store   = "$env:USERPROFILE\GlonBackups",
  [string]$KeyFile = "$env:USERPROFILE\.ssh\glon_backup_pull_ed25519",
  [string]$Script  = "$PSScriptRoot\Pull-GlonBackups.ps1"
)
$ErrorActionPreference = "Stop"

New-Item -ItemType Directory -Force -Path $Store | Out-Null
# Owner-only access: drop inherited permissions, grant the current user full control.
& icacls.exe $Store /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" | Out-Null

New-Item -ItemType Directory -Force -Path (Split-Path $KeyFile) | Out-Null
if (-not (Test-Path $KeyFile)) {
  & ssh-keygen.exe -t ed25519 -N '""' -C "glon-backup-pull" -f $KeyFile | Out-Null
}
& icacls.exe $KeyFile /inheritance:r /grant:r "$($env:USERNAME):R" | Out-Null

$pub = (Get-Content "$KeyFile.pub" -Raw).Trim()
Write-Host ""
Write-Host "Add this ONE line to /home/graham/.ssh/authorized_keys on the VPS:"
Write-Host ""
Write-Host "restrict,command=`"/usr/bin/python3 /home/graham/glon-ops/bin/glon_backup_serve.py`" $pub"
Write-Host ""

$action  = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Script`""
$trigger = @( (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME), (New-ScheduledTaskTrigger -Daily -At 9am) )
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 30) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 10)
Register-ScheduledTask -TaskName "Glon backup pull" -Action $action -Trigger $trigger -Settings $settings -Description "GL-LANG-OPS-JAN27 off-server backup pull" -Force | Out-Null
Write-Host "Scheduled task 'Glon backup pull' registered (at logon, daily 09:00, catch-up when missed)."
Write-Host "After adding the authorized_keys line, test with:  powershell -File `"$Script`""
