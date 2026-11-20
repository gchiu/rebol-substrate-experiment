@echo off
setlocal
set "ROOT=%~dp0"
set "GLON_ROOT=%ROOT%glon-root"
set "GCS9_MATERIALS=%GLON_ROOT%\experiments\glon-gcs13-lighting-probes\scenes\cargo-gcs13.gcs"
set "GCS13_PROBE_MODE=%GCS13_PROBE_MODE%"
if not defined GCS13_PROBE_MODE set "GCS13_PROBE_MODE=full"
"%ROOT%glon-gcs13.exe" --arch "%GLON_ROOT%\experiments\glon-gcs13-lighting-probes\specs\spaceship-gcs13.glon"
