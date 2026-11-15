param(
  [Parameter(Mandatory=$true)][string]$Exe,
  [Parameter(Mandatory=$true)][string]$Dir,
  [int]$Width=960,
  [int]$Height=600
)
$ErrorActionPreference = "Stop"
$statePath = Join-Path $Dir "state.txt"
$csvPath = Join-Path $Dir "process-samples.csv"
Remove-Item $statePath,$csvPath -ErrorAction SilentlyContinue
$env:DOOM_ROOT = (Resolve-Path (Join-Path (Split-Path -Parent $Exe) "..\..\..")).Path
$logPath = Join-Path $Dir "audit-stdout.log"
$proc = Start-Process -FilePath $Exe -ArgumentList @("--mem-audit",$Dir,$Width,$Height) -PassThru -WorkingDirectory (Split-Path -Parent $Exe) -RedirectStandardOutput $logPath
Start-Sleep -Milliseconds 200
"state,working_private,private_bytes,working_set,working_set_peak,virtual_bytes,virtual_bytes_peak,gpu_total,gpu_dedicated,gpu_shared" | Out-File -Encoding ascii $csvPath
$last = ""
$deadline = (Get-Date).AddSeconds(75)
while(-not $proc.HasExited -and (Get-Date) -lt $deadline) {
  if(Test-Path $statePath) {
    $cur = (Get-Content -Raw $statePath).Trim()
    if($cur -ne "" -and $cur -ne $last) {
      $last = $cur
      $proc.Refresh()
      $name = $proc.ProcessName
      $gp = Get-Process -Id $proc.Id
      $wp=0; $pb=[int64]$gp.PrivateMemorySize64; $ws=[int64]$gp.WorkingSet64; $wsp=[int64]$gp.PeakWorkingSet64; $vb=[int64]$gp.VirtualMemorySize64; $vbp=0
      try {
        $pw=Get-Counter -Counter "\Process V2(*)\Working Set - Private" -MaxSamples 1 -ErrorAction Stop
        foreach($o in $pw.CounterSamples) { if($o.InstanceName -like "$name*") { $wp=[int64]$o.CookedValue; break } }
      } catch {}
      try {
        $gpuAll=Get-Counter -Counter "\GPU Process Memory(*)\Total Committed" -MaxSamples 1 -ErrorAction Stop
        $gpuTotal=0; $gpuDed=0; $gpuShared=0
        foreach($g in $gpuAll.CounterSamples) {
          if($g.InstanceName -match "pid_$($proc.Id)_") { $gpuTotal += [int64]$g.CookedValue }
        }
        $gpuAll2=Get-Counter -Counter "\GPU Process Memory(*)\Dedicated Usage" -MaxSamples 1 -ErrorAction Stop
        foreach($g in $gpuAll2.CounterSamples) { if($g.InstanceName -match "pid_$($proc.Id)_") { $gpuDed += [int64]$g.CookedValue } }
        $gpuAll3=Get-Counter -Counter "\GPU Process Memory(*)\Shared Usage" -MaxSamples 1 -ErrorAction Stop
        foreach($g in $gpuAll3.CounterSamples) { if($g.InstanceName -match "pid_$($proc.Id)_") { $gpuShared += [int64]$g.CookedValue } }
      } catch { $gpuTotal=0; $gpuDed=0; $gpuShared=0 }
      $line = "$cur,$wp,$pb,$ws,$wsp,$vb,$vbp,$gpuTotal,$gpuDed,$gpuShared"
      $line | Out-File -Encoding ascii -Append $csvPath
      Write-Host $line
    }
  }
  Start-Sleep -Milliseconds 50
}
if(-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue }
