@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "M3POD_WSL_DISTRO=%M3POD_WSL_DISTRO%"
if "%M3POD_WSL_DISTRO%"=="" set "M3POD_WSL_DISTRO=m3pod"
set "M3POD_WSL_HOME=%M3POD_WSL_HOME%"
if "%M3POD_WSL_HOME%"=="" set "M3POD_WSL_HOME=/mnt/g/m3pod/data"

where podman >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    python "%SCRIPT_DIR%..\m3pod.py" %*
    exit /b %ERRORLEVEL%
)

wsl -l -q 2>nul | findstr /i /x "%M3POD_WSL_DISTRO%" >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    for /f "delims=" %%P in ('wsl -d %M3POD_WSL_DISTRO% -- wslpath -u "%SCRIPT_DIR%..\m3pod.py"') do set "WSL_SCRIPT=%%P"
    wsl -d %M3POD_WSL_DISTRO% -- env M3POD_HOME="%M3POD_WSL_HOME%" python3 "%WSL_SCRIPT%" %*
    exit /b %ERRORLEVEL%
)

python "%SCRIPT_DIR%..\m3pod.py" %*
exit /b %ERRORLEVEL%
