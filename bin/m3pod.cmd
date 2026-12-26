@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
for %%I in ("%SCRIPT_DIR%..") do set "REPO_DIR=%%~fI"
set "M3POD_WSL_DISTRO=%M3POD_WSL_DISTRO%"
if "%M3POD_WSL_DISTRO%"=="" set "M3POD_WSL_DISTRO=m3pod"
set "M3POD_WSL_HOME=%M3POD_WSL_HOME%"
if "%M3POD_WSL_HOME%"=="" set "M3POD_WSL_HOME=/mnt/g/m3pod/data"

where podman >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python "%REPO_DIR%\m3pod.py" %*
    exit /b %ERRORLEVEL%
)

wsl -d %M3POD_WSL_DISTRO% -- true <nul >nul 2>nul
if %ERRORLEVEL% EQU 0 goto :run_wsl

python "%REPO_DIR%\m3pod.py" %*
exit /b %ERRORLEVEL%

:run_wsl
for /f "delims=" %%P in ('wsl -d %M3POD_WSL_DISTRO% -- wslpath -u "%REPO_DIR%" ^<nul') do set "WSL_REPO=%%P"
wsl -d %M3POD_WSL_DISTRO% -- env M3POD_HOME="%M3POD_WSL_HOME%" python3 "%WSL_REPO%/m3pod.py" %*
exit /b %ERRORLEVEL%
