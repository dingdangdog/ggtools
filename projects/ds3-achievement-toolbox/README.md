# 全成就指引工具-黑暗之魂3

Windows 桌面工具：检测成就与收集缺口，提供剧情装备全收集、重要物收集、游戏内迷你浮窗，以及必须离线使用的掉落率助手。最终用户直接运行 `dist\DS3AchievementGuide-0.0.2.exe`，无需安装 Python。

界面操作见 [`docs/20261220_130340_全成就工具箱使用说明.md`](../../docs/20261220_130340_全成就工具箱使用说明.md)。下文列出开发、测试、打包和命令行用法。

## 环境要求

| 用途 | 要求 |
| --- | --- |
| 运行已打包 exe | Windows 10/11，本机已安装 Edge WebView2 Runtime（Win10/11 通常已自带） |
| 源码运行、测试 | Python 3.10+（Windows 官方安装包需勾选 `tcl/tk`） |
| 默认暗金界面 | 额外安装 `pywebview`；未安装时自动回退到 Tkinter 界面 |
| 打包 exe | Windows + Python 3；`build_desktop.py` 会自动创建 `.venv-build` 并安装 PyInstaller 与 pywebview |
| 成就检测 | 本机 Steam 与《黑暗之魂 3》存档；程序会自动扫描路径 |
| 掉落助手 | 本机游戏目录中的 `Data0.bdt`；使用期间必须 Steam 离线。誓约物图标随程序内置，不依赖用户本机游戏文件来显示 |

打包必须使用工作区共用图标 `logo/app.ico`。缺少该文件时打包会直接失败。

## 最终用户：启动程序

在本目录执行：

```powershell
cd projects\ds3-achievement-toolbox
.\dist\DS3AchievementGuide-0.0.2.exe
```

也可以双击 `start_toolbox.bat`。该脚本优先启动上述 exe；没有 exe 时回退到 Python 源码。改完源码后不要用它核对最新界面，因为 exe 里仍是上次打包时的页面。开发时请双击 `start_dev.bat`。

若还没有 `dist\DS3AchievementGuide-0.0.2.exe`，先按下文「打包构建」生成。`dist/` 默认不入库，请到资源管理器打开 `projects\ds3-achievement-toolbox\dist\` 查看该 exe；部分编辑器文件树会隐藏被忽略的目录。

游戏中热键：

- `F6` / `F7`：切换上一项或下一项未完成成就
- `F8`：打开或收起迷你浮窗
- `F9`：锁定浮窗，或解锁后拖动
- `F10`：暂时隐藏或重新显示
- `F5`：刷新存档与成就进度

掉落助手会改游戏参数。开启必掉或恢复原版前，请完全退出游戏。掉落页会显示当前文件是原版还是已开启必掉，并持续检测游戏是否仍在运行。开启必掉后保持 Steam 离线；刷完后先完全退出游戏并恢复原版，再恢复联机。

## 开发环境

### 1. 进入项目目录

```powershell
cd D:\Code\gamemods\projects\ds3-achievement-toolbox
python --version
```

确认输出为 Python 3.10 或更高。若 `python` 不可用，可改用 `py -3`。

### 2. 安装界面依赖

命令行检测、掉落助手和单元测试只依赖标准库。要打开默认 WebView2 界面，安装：

```powershell
python -m pip install "pywebview>=5.3,<7"
```

可选：单独建开发虚拟环境。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install "pywebview>=5.3,<7"
```

### 3. 源码启动桌面程序

开发时双击 `start_dev.bat`。它始终用 Python 读取当前源码和 `ds3_toolbox\ui\web\` 里的页面，不会启动 `dist\DS3AchievementGuide-0.0.2.exe`。

```powershell
.\start_dev.bat
python ds3_achievement_toolbox.py
```

常用启动参数：

```powershell
# 直接进入右上角迷你穿透 HUD
python ds3_achievement_toolbox.py --mini

# 启动后打开指定页：overview / guide / gear / keys / drop / overlay / save / toolbox
python ds3_achievement_toolbox.py --tab guide
python ds3_achievement_toolbox.py --tab keys
python ds3_achievement_toolbox.py --tab toolbox
python ds3_achievement_toolbox.py --tab drop
python ds3_achievement_toolbox.py --tab overlay
python ds3_achievement_toolbox.py --tab save

# 强制使用 Tkinter 兼容界面
python ds3_achievement_toolbox.py --legacy-tk

# 查看版本与全部参数
python ds3_achievement_toolbox.py --version
python ds3_achievement_toolbox.py --help
```

`start_dev.bat` 会把参数原样传给源码入口。`start_toolbox.bat` 会把参数传给已打包 exe；没有 exe 时才回退到源码：

```powershell
.\start_dev.bat --mini
.\start_dev.bat --tab guide
.\start_toolbox.bat --mini
.\start_toolbox.bat --tab guide
```

## 测试

在本目录执行：

```powershell
python -m unittest discover -s tests -v
```

只跑某一组测试：

```powershell
python -m unittest tests.test_guide -v
python -m unittest tests.test_drop -v
python -m unittest tests.test_toolbox -v
```

## 打包构建

打包机需要已安装 Python 3，并存在工作区图标 `logo\app.ico`。打包前先关闭正在运行的 `DS3AchievementGuide-0.0.2.exe`，否则旧文件被占用，无法覆盖。

在资源管理器中进入 `projects\ds3-achievement-toolbox`，双击 `build_desktop.bat`。窗口会停留并显示成功或失败，按任意键关闭。

也可以在该目录打开 PowerShell 执行：

```powershell
cd projects\ds3-achievement-toolbox
.\build_desktop.bat
```

等价命令：

```powershell
python build_desktop.py
```

打包脚本会：

1. 检查 `logo\app.ico`
2. 若内置成就图标或誓约物图标缺失，先从打包机的 Steam / 游戏目录收集并写入程序资源；物品图标会压到 160 像素后再打进 exe
3. 在 `.venv-build` 中准备 PyInstaller 与 pywebview
4. 确认旧 exe 未被占用后，清空 `build\`、`dist\`
5. 按 `DS3AchievementToolbox.spec` 生成单文件窗口程序，文件名携带 `__version__`，图标打进 exe 内部

成功后产物为：

```text
projects\ds3-achievement-toolbox\dist\DS3AchievementGuide-0.0.2.exe
```

最终用户只需这一个 exe。界面图标随程序携带，不依赖用户自己的 Steam 缓存或游戏文件。不要把 `Data0.bdt`、`.sl2` 一起分发。

## 命令行

无参数时打开图形界面。带 `--dump`、`--inspect`、`--restore`、`--list-covenants` 等参数时走命令行。

已打包的 exe 同样支持这些参数：

```powershell
.\dist\DS3AchievementGuide-0.0.2.exe --dump
.\dist\DS3AchievementGuide-0.0.2.exe --list-covenants
```

### 成就缺口

```powershell
# 打印当前角色尚未完成的成就与收集缺口
python ds3_achievement_toolbox.py --dump

# 打印全部 43 项成就
python ds3_achievement_toolbox.py --dump --all

# 指定存档与角色栏（0-9）
python ds3_achievement_toolbox.py --dump --save "$env:APPDATA\DarkSoulsIII\<SteamID>\DS30000.sl2" --slot 0
```

### 离线掉落助手

先列出内置可刷誓约道具代号：

```powershell
python ds3_achievement_toolbox.py --list-covenants
```

代号：`concord`（约定之证）、`shackle`（枷锁脊椎骨）、`sunlight`（太阳徽章）、`swordgrass`（狼血剑草）、`dregs`（人心沉淀物）、`tongue`（发青舌头）、`ornament`（费莲诺尔枪饰）。

```powershell
# 检查当前 Data0.bdt 掉率；省略 -i 时自动扫描游戏目录
python ds3_achievement_toolbox.py drop --inspect
python ds3_achievement_toolbox.py drop -i "C:\SteamLibrary\steamapps\common\DARK SOULS III\Game\Data0.bdt" --inspect

# 生成 Mod 包到 output\（默认 covenant 模式）
python ds3_achievement_toolbox.py drop -c concord,shackle -q 2

# 指定输出目录
python ds3_achievement_toolbox.py drop -o .\output -m covenant -c sunlight

# 全物品模式：all = 誓约优先；all-fair = 保留原始权重
python ds3_achievement_toolbox.py drop -m all
python ds3_achievement_toolbox.py drop -m all-fair

# 额外指定必掉 Goods ID（支持 0x 十六进制）
python ds3_achievement_toolbox.py drop --extra-goods 372,0x176

# 生成后备份原版并安装到游戏目录（必须离线）
python ds3_achievement_toolbox.py drop --install -c concord

# 从备份还原原版 Data0.bdt，并做 SHA-256 校验
python ds3_achievement_toolbox.py drop --restore
```

`drop` 子命令可以省略，直接写 `--inspect`、`--restore` 等参数效果相同。

生成结果默认写在：

```text
output\mod\Data0.bdt
output\modengine.ini
output\patch_report.txt
```

`modengine.ini` 默认带 `blockNetworkAccess=1`。推荐用 Mod Engine 离线加载；若选择安装到游戏目录，刷完后必须执行还原。

## 运行时目录

源码运行时，掉落助手的可写目录在项目根下；从 `dist\` 启动 exe 时，写在 exe 同级目录。存档备份默认写到当前用户的 Documents 文件夹。在界面里更改备份存放目录时，已有历史备份会一起迁到新目录。

| 目录 | 内容 |
| --- | --- |
| `output\` | 掉落助手生成的 Mod 包与报告 |
| `backup\` | 原版 `Data0.bdt` 备份与清单 |
| 系统 Documents 下的 `DS3AchievementGuide\` | 本地存档备份，跟随当前用户实际 Documents 路径 |

这些目录以及 `Data0.bdt`、`.sl2` 都不要提交进仓库。

## 约束

- 成就检测与指引读取存档和 Steam 成就缓存，不修改成就进度，不注入进程，不伪造成就。
- 存档备份可在确认后把所选备份覆盖回当前 `DS30000.sl2`。
- 掉落助手只改 `Data0.bdt` 副本中可重复刷的怪物掉落，不改宝箱、尸体、剧情或 Boss 一次性奖励。
- 使用掉落 Mod 期间必须离线；刷完后还原原版再联机。
