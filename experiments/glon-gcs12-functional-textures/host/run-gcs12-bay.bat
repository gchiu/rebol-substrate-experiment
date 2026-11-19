@echo off
setlocal
set "ROOT=%~dp0"
set "GLON_ROOT=%ROOT%glon-root"
set "GCS9_MATERIALS=%GLON_ROOT%\experiments\glon-gcs12-functional-textures\scenes\cargo-quod.gcs"
"%ROOT%glon-gcs12.exe" --arch "%GLON_ROOT%\experiments\glon-gcs12-functional-textures\specs\spaceship-quod.glon"
