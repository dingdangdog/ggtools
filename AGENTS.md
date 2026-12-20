# AGENTS.md

本仓库是游戏模组统一管理工作区。当前收录《黑暗之魂 3》相关项目。AI 在改代码前先读本文件和对应项目的 `AGENTS.md`。

## 工作区结构

```text
gamemods/
├── AGENTS.md                      # 本文件：工作区总览
├── README.md                      # 给人看的入口说明
├── logo/                          # 工作区共用 logo 与 Windows 图标
├── docs/                          # 使用说明、手册
├── design/                        # 设计文档
├── changelog/                     # 每次代码修改后的变更记录
├── .cursor/rules/                 # 持久规则
└── projects/
    └── ds3-achievement-toolbox/   # 【主项目】全成就指引工具-黑暗之魂3（指引 + 掉落助手整合版）
```

不要把新项目文件摊回仓库根目录；原有独立子项目（`ds3-achievement-guide` 与 `ds3-guaranteed-drop`）已验证完全整合进 `ds3-achievement-toolbox` 并已移除，原版 `Data0.bdt.original` 备份已迁移至 `projects/ds3-achievement-toolbox/backup/`。

## 项目一览

| 目录 | 作用 | 入口 |
| --- | --- | --- |
| `projects/ds3-achievement-toolbox` | **全成就指引工具-黑暗之魂3**：总览仪表盘、只读成就指引、剧情装备全收集、重要物收集、迷你穿透 HUD、全屏适配、本地存档备份与应用、离线掉落率助手 | 开发看最新界面用 `start_dev.bat`；已打包程序用 `dist/DS3AchievementGuide-<版本号>.exe` / `start_toolbox.bat` |

## 通用约束

- 回复与文档使用简体中文。每个现有及以后新建的工具都必须实现多语言支持，至少覆盖简体中文、日语、英语；默认跟随系统语言，系统语言不受支持时默认英语。
- 所有子项目以及以后新建的项目，打包 Windows exe 时必须使用工作区共用图标 `logo/app.ico`。源图为 `logo/logo_2048x2048.png`，`logo/` 中其余文件作为备用素材保留。PyInstaller 的 `EXE(..., icon=...)` 必须指向该图标；窗口程序启动后也应设置同一图标。
- 只读分析玩家自己的存档与本机 Steam 成就缓存。禁止修补或伪造成就进度。存档备份工具可在用户确认后，把所选备份覆盖回当前存档。
- 禁止把 `Data0.bdt`、`.sl2` 提交进仓库或打包分发。工具界面用的成就图标和誓约物图标在打包时写入程序，随 exe 分发。
- 掉落 Mod 会改游戏参数，必须默认离线；成就指引是只读工具，不改游戏文件。
- 每个现有及以后新建的工具，版本号初始一律为 `0.0.1`。日常改代码不要自动升版本；仅在用户明确要求发布时，手动修改版本号。当前主项目版本定义在 `projects/ds3-achievement-toolbox/ds3_toolbox/__init__.py` 的 `__version__`，界面占位文案需与该值保持一致。打包产物的 exe 文件名必须携带该版本号，例如 `DS3AchievementGuide-0.0.1.exe`。
- 修改代码后，在 `changelog/` 新增带日期时间前缀的记录。
- 长篇说明放到 `docs/`，设计说明放到 `design/`。
- 不要生成 Prisma / 数据库迁移脚本。

## 常用命令

```powershell
# 全成就指引工具测试（主项目）
cd projects\ds3-achievement-toolbox
python -m unittest discover -s tests -v

# 开发时看最新源码界面
.\start_dev.bat
# 或
python ds3_achievement_toolbox.py

# 启动已打包桌面程序
.\dist\DS3AchievementGuide-0.0.1.exe
# 或
.\start_toolbox.bat
```

## 本机已知路径（开发机）

- 游戏：`C:\SteamLibrary\steamapps\common\DARK SOULS III\Game\`（版本 1.15.2）
- 存档：`%APPDATA%\DarkSoulsIII\<SteamID>\DS30000.sl2`
- Steam：`D:\steam`（以注册表 `HKCU\Software\Valve\Steam\SteamPath` 为准）

这些路径只用于本机调试。代码必须自动扫描，不能写死。
