<#
.SYNOPSIS
  GL-LANG-OPS-JAN27: pull encrypted Glon Languages backups from the VPS to this computer.

.DESCRIPTION
  Runs from Task Scheduler (see Register-GlonBackupPull.ps1) at logon and daily,
  and catches up whenever it runs: every archive still in the server's outbox
  (14 days) that is not yet here is fetched, its SHA-256 checked and an ack
  sent back. A missed day or week is recovered on the next run.

  The archives are encrypted on the server to a recipient certificate; this
  script never decrypts them. Keep the matching private key and its passphrase
  safe and separate (see backup/README.md): without them the backups cannot be read.

  Uses the Windows OpenSSH client and a dedicated key whose server-side entry
  can only run the backup-pull command (list, get, ack, status).

  Problems (failed download, checksum mismatch, a server backup older than
  36 hours, server alerts) are written to the log and shown in a message box.
#>
param(
  [string]$Server   = "graham@160.30.240.168",
  [string]$KeyFile  = "$env:USERPROFILE\.ssh\glon_backup_pull_ed25519",
  [string]$Store    = "$env:USERPROFILE\GlonBackups",
  [int]$KeepDays    = 90,
  [switch]$Quiet
)
$ErrorActionPreference = "Stop"
$log = Join-Path $Store "pull.log"
$problems = New-Object System.Collections.Generic.List[string]
New-Item -ItemType Directory -Force -Path $Store | Out-Null

function Log([string]$m) { $line = "{0:u} {1}" -f (Get-Date).ToUniversalTime(), $m; Add-Content -Path $log -Value $line; Write-Host $line }
function Remote([string]$cmd) {
  $out = & ssh.exe -i $KeyFile -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 $Server $cmd
  if ($LASTEXITCODE -ne 0) { throw "ssh '$cmd' failed (exit $LASTEXITCODE)" }
  return ($out -join "`n")
}

try {
  $list = Remote "list" | ConvertFrom-Json
} catch {
  $problems.Add("Cannot reach the server: $($_.Exception.Message)")
  $list = $null
}

if ($list) {
  foreach ($a in $list.archives) {
    $dst = Join-Path $Store $a.archive
    if (Test-Path $dst) {
      if ((Get-FileHash $dst -Algorithm SHA256).Hash.ToLower() -eq $a.sha256) { continue }
      Log "existing copy of $($a.archive) has the wrong checksum; fetching again"
    }
    $part = "$dst.part"
    # cmd.exe redirection keeps the bytes exactly; PowerShell 5 '>' would re-encode them.
    & cmd.exe /c "ssh.exe -i `"$KeyFile`" -o BatchMode=yes -o ConnectTimeout=20 $Server get $($a.archive) > `"$part`""
    if ($LASTEXITCODE -ne 0) { $problems.Add("Download failed: $($a.archive)"); continue }
    $h = (Get-FileHash $part -Algorithm SHA256).Hash.ToLower()
    if ($h -ne $a.sha256) { $problems.Add("Checksum mismatch: $($a.archive)"); Remove-Item $part; continue }
    Move-Item -Force $part $dst
    & cmd.exe /c "ssh.exe -i `"$KeyFile`" -o BatchMode=yes $Server get $($a.manifest) > `"$(Join-Path $Store $a.manifest)`""
    Remote "ack $($a.archive) $h" | Out-Null
    Log "stored $($a.archive) ($($a.bytes) bytes, sha256 verified, acknowledged)"
  }
  $b = $list.backup
  $age = if ($b -and $b.last_success_at) { ($list.server_time - $b.last_success_at) / 3600 } else { 9999 }
  if ($age -gt 36) { $problems.Add(("The last server backup is {0:N0} hours old" -f $age)) }
  if ($b -and $b.last_error -and $b.last_error_at -gt $b.last_success_at) { $problems.Add("Server backup error: $($b.last_error)") }
  if ($list.health -and $list.health.ok -eq $false) { $problems.Add("Server health alerts: " + (($list.health.alerts) -join "; ")) }
}

# Local retention: only files that follow the backup naming pattern.
Get-ChildItem $Store -File | Where-Object {
  $_.Name -match '^\d{8}T\d{6}Z(-[a-z0-9-]+)?\.(tar\.zst\.cms|manifest\.json)$' -and $_.LastWriteTime -lt (Get-Date).AddDays(-$KeepDays)
} | ForEach-Object { Log "retention: removing $($_.Name)"; Remove-Item $_.FullName }

$count = (Get-ChildItem $Store -Filter *.tar.zst.cms).Count
if ($problems.Count -eq 0) {
  Log "ok: $count archives held locally"
} else {
  foreach ($p in $problems) { Log "PROBLEM: $p" }
  if (-not $Quiet) {
    Add-Type -AssemblyName PresentationFramework
    [System.Windows.MessageBox]::Show(($problems -join "`n") + "`n`nSee $log", "Glon backup check", "OK", "Warning") | Out-Null
  }
  exit 1
}
