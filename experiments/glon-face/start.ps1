# start.ps1 -- the face measurement window on Windows: the helper runs in
# Windows, the Glon window in WSL.  Closing the window stops the helper.
#     powershell -ExecutionPolicy Bypass -File start.ps1 -Photos FOLDER [-Mark]
# -Mark: place the points by hand; the automatic ones are not shown
param([Parameter(Mandatory)][string]$Photos,
      [switch]$Mark,
      [string]$Tools = 'D:\glon-tools\face')       # README.md, "Set up"
$app = if ($Mark) { 'mark_app' } else { 'face_app' }
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$root = (Resolve-Path "$here\..\..").Path
$photos = (Resolve-Path $Photos).Path
$linux = { param($p) '/mnt/' + $p.Substring(0, 1).ToLower() + $p.Substring(2).Replace('\', '/') }
$r = & $linux $root
wsl.exe -e sh -c "cd '$r' && make -s -C view build/glon_demo_4m && sh experiments/glon-face/build.sh"
if ($LASTEXITCODE) { throw 'the Glon window could not be built' }
$helper = Start-Process "$Tools\lite\Scripts\python.exe" -PassThru -WindowStyle Hidden -ArgumentList `
    "-B `"$here\helper.py`" `"$photos`" --model `"$Tools\models\face_landmarker.task`""
try {
    wsl.exe -e sh -c "cd '$r' && ./view/build/glon_demo_4m --root . --vocab-vid --app experiments/glon-face/build/$app.glon --width 1260 --height 690"
} finally {
    # the environment's python.exe is a launcher: stop the program it started too
    Get-CimInstance Win32_Process -Filter "ParentProcessId=$($helper.Id)" | ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
    Stop-Process -Id $helper.Id -ErrorAction SilentlyContinue
}
