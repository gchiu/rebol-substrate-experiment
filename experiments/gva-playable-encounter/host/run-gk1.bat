@echo off
setlocal
set "HERE=%~dp0"
set "GLON_ROOT=%HERE%glon-root"
set "GCS9_MATERIALS=%GLON_ROOT%\experiments\gva-playable-encounter\scenes\cargo-quod.gcs"
set "GCS11_OBJECTS=1"
cd /d "%HERE%"
glon-gva.exe --gva "%GLON_ROOT%\experiments\gva-playable-encounter\specs\spaceship-quod.glon"
