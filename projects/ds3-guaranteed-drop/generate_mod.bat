@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"

set "EXE=%~dp0dist\DS3誓约掉落工具.exe"
if exist "%EXE%" (
    if "%~1"=="" (
        start "" "%EXE%"
    ) else (
        start "" "%EXE%" --gui --input "%~1"
    )
    exit /b 0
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
    echo 请先运行 build_desktop.bat 生成 dist\DS3誓约掉落工具.exe，或安装 Python 3 后重试。
    pause
    exit /b 1
)
if "%~1"=="" (
    %PY_CMD% "%~dp0ds3_guaranteed_drop.py" --gui
) else (
    %PY_CMD% "%~dp0ds3_guaranteed_drop.py" --gui --input "%~1"
)
endlocal
