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
    echo [ERROR] 未找到 Python 3。打包独立 exe 需要开发机已安装 Python 3。
    pause
    exit /b 1
)

%PY_CMD% "%~dp0build_desktop.py"
set "RC=%errorlevel%"
if not %RC%==0 (
    echo [ERROR] 打包失败，错误码 %RC%。
    pause
    exit /b %RC%
)
echo.
echo 打包成功：dist\DS3全成就工具箱.exe
endlocal
