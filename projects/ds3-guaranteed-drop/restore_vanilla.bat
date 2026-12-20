@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

set "EXE=%~dp0dist\DS3誓约掉落工具.exe"
if exist "%EXE%" (
    "%EXE%" --restore
    echo.
    pause
    exit /b %errorlevel%
)

set "PY_CMD="
where python >nul 2>&1
if %errorlevel%==0 set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>&1
    if %errorlevel%==0 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [ERROR] 未找到独立桌面程序，也未找到 Python 3。
    pause
    exit /b 1
)
%PY_CMD% "%~dp0ds3_guaranteed_drop.py" --restore
echo.
pause
endlocal
