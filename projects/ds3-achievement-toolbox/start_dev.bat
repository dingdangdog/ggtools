@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo [DEV] Starting from Python source.
echo [DEV] 正在用 Python 源码启动，读取当前目录里的最新界面文件。
echo [DEV] This script never launches the packaged dist\DS3AchievementGuide-*.exe.
echo [DEV] 本脚本不会启动已打包的 exe。

set "PY_EXE="
set "PY_LAUNCHER="
if exist "%~dp0.venv\Scripts\python.exe" set "PY_EXE=%~dp0.venv\Scripts\python.exe"
if not defined PY_EXE (
    where python >nul 2>&1
    if not errorlevel 1 set "PY_EXE=python"
)
if not defined PY_EXE (
    where py >nul 2>&1
    if not errorlevel 1 set "PY_LAUNCHER=py -3"
)
if not defined PY_EXE if not defined PY_LAUNCHER (
    echo [ERROR] Python 3 not found. Source launch requires Python 3.10+.
    echo [ERROR] 未找到 Python 3。源码启动需要 Python 3.10 或更高版本。
    pause
    exit /b 1
)

set PYTHONUTF8=1
if defined PY_EXE (
    "%PY_EXE%" -c "import webview" >nul 2>&1
) else (
    %PY_LAUNCHER% -c "import webview" >nul 2>&1
)
if errorlevel 1 (
    echo [WARN] pywebview is not installed. The app will fall back to the Tkinter UI.
    echo [WARN] 未安装 pywebview，将回退到 Tkinter 界面。
    echo [WARN] Install with: python -m pip install "pywebview>=5.3,<7"
    echo [WARN] 请先执行: python -m pip install "pywebview>=5.3,<7"
)

if defined PY_EXE (
    "%PY_EXE%" "%~dp0ds3_achievement_toolbox.py" %*
) else (
    %PY_LAUNCHER% "%~dp0ds3_achievement_toolbox.py" %*
)
if errorlevel 1 pause
endlocal
