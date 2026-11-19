@echo off
setlocal
set "GLON_ROOT=%~dp0glon-root"
if "%~1"=="" (
    "%~dp0glon-gcs11.exe" --arch "%GLON_ROOT%\experiments\glon-gcs11-materials\specs\spaceship.glon"
) else (
    "%~dp0glon-gcs11.exe" %*
)
