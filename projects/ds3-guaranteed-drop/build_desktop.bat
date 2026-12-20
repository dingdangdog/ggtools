@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY_CMD="
where python >nul 2>&1
if %errorlevel%==0 set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>&1
    if %errorlevel%==0 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [ERROR] 打包需要本机已安装 Python 3。最终用户运行 exe 时不需要 Python。
    pause
    exit /b 1
)
%PY_CMD% "%~dp0build_desktop.py"
if errorlevel 1 (
    echo [ERROR] 打包失败。
    pause
    exit /b 1
)
echo.
echo 可双击 dist\DS3誓约掉落工具.exe 启动。
pause
endlocal
