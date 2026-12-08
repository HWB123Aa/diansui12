@echo off
chcp 65001 >nul
cd /d "%~dp0"

if exist "电燧12.exe" (
    start "" "电燧12.exe"
    goto :eof
)

py -3 main.py
if errorlevel 1 (
    echo.
    echo 启动失败，请查看同目录下的 startup_error.log
    pause
)
