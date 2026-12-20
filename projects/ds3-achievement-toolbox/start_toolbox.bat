@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "APP_VERSION="
for /f "tokens=3" %%A in ('findstr /C:"__version__" "%~dp0ds3_toolbox\__init__.py"') do set "APP_VERSION=%%~A"

set "EXE="
if defined APP_VERSION if exist "%~dp0dist\DS3AchievementGuide-%APP_VERSION%.exe" (
    set "EXE=%~dp0dist\DS3AchievementGuide-%APP_VERSION%.exe"
)
if not defined EXE (
    for /f "delims=" %%F in ('dir /b /o-d "%~dp0dist\DS3AchievementGuide-*.exe" 2^>nul') do (
        if not defined EXE set "EXE=%~dp0dist\%%F"
    )
)
if not defined EXE if exist "%~dp0dist\DS3AchievementGuide.exe" (
    set "EXE=%~dp0dist\DS3AchievementGuide.exe"
)

if defined EXE (
    echo %*| findstr /I /C:"--dump" /C:"--inspect" /C:"--restore" /C:"--list-covenants" /C:"--help" /C:"-h" /C:"--version" >nul
    if not errorlevel 1 (
        "%EXE%" %*
        exit /b %ERRORLEVEL%
    )
    start "" "%EXE%" %*
    exit /b 0
)

set "PY_CMD="
where python >nul 2>&1
if not errorlevel 1 set "PY_CMD=python"
if not defined PY_CMD (
    where py >nul 2>&1
    if not errorlevel 1 set "PY_CMD=py -3"
)
if not defined PY_CMD (
    echo [ERROR] No desktop exe and no Python 3 found.
    echo [ERROR] 未找到独立桌面程序，也未找到 Python 3。
    echo Run build_desktop.bat first, or install Python 3.
    if defined APP_VERSION (
        echo 请先运行 build_desktop.bat 生成 dist\DS3AchievementGuide-%APP_VERSION%.exe，或安装 Python 3 后重试。
    ) else (
        echo 请先运行 build_desktop.bat 生成带版本号的 dist\DS3AchievementGuide-*.exe，或安装 Python 3 后重试。
    )
    pause
    exit /b 1
)
set PYTHONUTF8=1
%PY_CMD% "%~dp0ds3_achievement_toolbox.py" %*
if errorlevel 1 pause
endlocal
