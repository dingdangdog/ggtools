# 游戏模组工作区

统一管理游戏类小项目。当前主项目是「全成就指引工具-黑暗之魂3」。

## 子项目

| 目录 | 说明 | 详细用法 |
| --- | --- | --- |
| [`projects/ds3-achievement-toolbox`](projects/ds3-achievement-toolbox) | 只读成就指引、剧情装备全收集、重要物收集、迷你浮窗、存档备份、离线掉落率助手 | [项目 README](projects/ds3-achievement-toolbox/README.md) |

界面操作见 [`docs/20261220_130340_全成就工具箱使用说明.md`](docs/20261220_130340_全成就工具箱使用说明.md)。

## 全成就指引工具：常用命令

在仓库根目录执行。更完整的参数、测试和掉落助手命令见子项目 README。

### 启动已打包程序

```powershell
cd projects\ds3-achievement-toolbox
.\dist\DS3AchievementGuide-0.0.1.exe
```

也可以双击 `start_toolbox.bat`。若还没有 exe，先打包。改完源码后不要用这个脚本看最新界面，它启动的是上次打包进 exe 的页面。

### 开发环境与源码运行

需要 Windows 与 Python 3.10+。默认暗金界面还需 `pywebview`。开发时双击 `start_dev.bat`，它始终用当前源码启动，不会打开已打包 exe：

```powershell
cd projects\ds3-achievement-toolbox
python -m pip install "pywebview>=5.3,<7"
.\start_dev.bat
```

也可以直接运行：

```powershell
python ds3_achievement_toolbox.py
```

### 测试

```powershell
cd projects\ds3-achievement-toolbox
python -m unittest discover -s tests -v
```

### 打包构建

打包机需要 Python 3，并存在工作区图标 `logo\app.ico`。先关闭正在运行的工具箱，再执行：

```powershell
cd projects\ds3-achievement-toolbox
.\build_desktop.bat
```

也可以在资源管理器中双击 `build_desktop.bat`。产物在 `projects\ds3-achievement-toolbox\dist\DS3AchievementGuide-0.0.1.exe`，文件名中的版本号与 `__version__` 一致。`dist/` 默认不入库，请用资源管理器打开该目录查看。最终用户无需安装 Python。

## 给 AI 的说明

请先阅读根目录 [`AGENTS.md`](AGENTS.md)。
