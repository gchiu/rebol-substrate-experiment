@echo off
setlocal
set "GLON_ROOT=%~dp0glon-root"
if "%~1"=="" (
    "%~dp0glon-gcs9.exe" --grid 10 10 42
) else (
    "%~dp0glon-gcs9.exe" %*
)
