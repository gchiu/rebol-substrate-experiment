@echo off
cd /d "%~dp0"
if "%~1"=="" (
    glon-gcs12-demo.exe --manifest demo\functional-demo.glon
) else (
    glon-gcs12-demo.exe %*
)
