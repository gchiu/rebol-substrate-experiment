param([string]$Exe,[string]$Dir)
$ErrorActionPreference="SilentlyContinue"
$env:DOOM_ROOT = (Resolve-Path (Join-Path (Split-Path -Parent $Exe) ".")).Path
$out=Join-Path $Dir "packaged-samples.csv"
"seconds,working_private,private_bytes,working_set,working_set_peak,virtual_bytes,virtual_bytes_peak,gpu_total,gpu_dedicated,gpu_shared" | Out-File -Encoding ascii $out
$p=Start-Process -FilePath $Exe -WorkingDirectory (Split-Path -Parent $Exe) -PassThru -RedirectStandardOutput (Join-Path $Dir "packaged-stdout.log")
foreach($sec in @(0.2,0.5,1,2,3,4)) {
  Start-Sleep -Milliseconds ([int]($sec*1000) - ($(if($script:last){$script:last*1000}else{0})))
  $script:last=$sec; $p.Refresh(); if($p.HasExited){break}
  $gp=Get-Process -Id $p.Id
  $wp=0
  $pw=Get-Counter -Counter "\Process V2(*)\Working Set - Private" -MaxSamples 1
  foreach($o in $pw.CounterSamples){if($o.InstanceName -like "$($gp.ProcessName)*"){$wp=[int64]$o.CookedValue;break}}
  $gt=0;$gd=0;$gs=0
  $ga=Get-Counter -Counter "\GPU Process Memory(*)\Total Committed" -MaxSamples 1
  foreach($o in $ga.CounterSamples){if($o.InstanceName -match "pid_$($p.Id)_"){$gt += [int64]$o.CookedValue}}
  $ga=Get-Counter -Counter "\GPU Process Memory(*)\Dedicated Usage" -MaxSamples 1
  foreach($o in $ga.CounterSamples){if($o.InstanceName -match "pid_$($p.Id)_"){$gd += [int64]$o.CookedValue}}
  $ga=Get-Counter -Counter "\GPU Process Memory(*)\Shared Usage" -MaxSamples 1
  foreach($o in $ga.CounterSamples){if($o.InstanceName -match "pid_$($p.Id)_"){$gs += [int64]$o.CookedValue}}
  "$sec,$wp,$($gp.PrivateMemorySize64),$($gp.WorkingSet64),$($gp.PeakWorkingSet64),$($gp.VirtualMemorySize64),$($gp.PeakVirtualMemorySize64),$gt,$gd,$gs" | Out-File -Encoding ascii -Append $out
}
Stop-Process -Id $p.Id -Force
