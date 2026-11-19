@echo off
setlocal
set "GLON_ROOT=%~dp0glon-root"
if "%~1"=="" (
    "%~dp0glon-gcs10.exe" --arch "%GLON_ROOT%\experiments\glon-gcs10-architecture\specs\spaceship.glon"
) else (
    "%~dp0glon-gcs10.exe" %*
)
