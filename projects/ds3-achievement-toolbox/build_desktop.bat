@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY_CMD="
where python >nul 2>&1
if not errorlevel 1 set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>&1
    if not errorlevel 1 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [ERROR] Python 3 not found. Building the desktop exe requires Python 3.
    echo [ERROR] 未找到 Python 3。打包独立 exe 需要开发机已安装 Python 3。
    pause
    exit /b 1
)

set PYTHONUTF8=1
%PY_CMD% "%~dp0build_desktop.py"
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo [ERROR] Build failed, exit code %RC%.
    echo [ERROR] 打包失败，错误码 %RC%。
    pause
    exit /b %RC%
)
echo.
set "APP_VERSION="
for /f "tokens=3" %%A in ('findstr /C:"__version__" "%~dp0ds3_toolbox\__init__.py"') do set "APP_VERSION=%%~A"
if defined APP_VERSION (
    echo Build succeeded: dist\DS3AchievementGuide-%APP_VERSION%.exe
    echo 打包成功：dist\DS3AchievementGuide-%APP_VERSION%.exe
) else (
    echo Build succeeded. See dist\ for the versioned exe.
    echo 打包成功。请到 dist\ 查看带版本号的 exe。
)
pause
endlocal
