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
    ├── ds3-achievement-toolbox/   # 【主项目】黑暗之魂 3 全成就工具箱（指引 + 掉落助手整合版）
    ├── ds3-achievement-guide/     # [旧版独立工具] 全成就游戏内指引
    └── ds3-guaranteed-drop/       # [旧版独立工具] 誓约物/掉落必定掉落生成器
```

原有根目录文件已确认全部属于 `ds3-guaranteed-drop`，已整体迁入该项目目录。不要把新项目文件重新摊回仓库根目录。

## 项目一览

| 目录 | 作用 | 入口 |
| --- | --- | --- |
| `projects/ds3-achievement-toolbox` | **整合版全成就工具箱**：总览仪表盘、只读成就指引、迷你穿透 HUD、全屏适配与离线掉落率助手 | `dist/DS3全成就工具箱.exe` / `start_toolbox.bat` |
| `projects/ds3-achievement-guide` | 旧版独立成就指引（已整合入工具箱） | `dist/DS3全成就指引.exe` / `start_guide.bat` |
| `projects/ds3-guaranteed-drop` | 旧版独立掉落工具（已整合入工具箱；保留原有 `backup/`） | `dist/DS3誓约掉落工具.exe` / `generate_mod.bat` |

## 通用约束

- 回复、文档、界面文案使用简体中文。
- 所有子项目以及以后新建的项目，打包 Windows exe 时必须使用工作区共用图标 `logo/app.ico`。源图为 `logo/logo_2048x2048.png`，`logo/` 中其余文件作为备用素材保留。PyInstaller 的 `EXE(..., icon=...)` 必须指向该图标；窗口程序启动后也应设置同一图标。
- 只读分析玩家自己的存档与本机 Steam 成就缓存。禁止写入、修补或伪造存档。
- 禁止把 `Data0.bdt`、`.sl2`、游戏本体资源提交进仓库或打包分发。
- 掉落 Mod 会改游戏参数，必须默认离线；成就指引是只读工具，不改游戏文件。
- 修改代码后，在 `changelog/` 新增带日期时间前缀的记录。
- 长篇说明放到 `docs/`，设计说明放到 `design/`。
- 不要生成 Prisma / 数据库迁移脚本。

## 常用命令

```powershell
# 全成就工具箱测试（主项目）
cd projects\ds3-achievement-toolbox
python -m unittest discover -s tests -v

# 启动全成就工具箱桌面程序
.\dist\DS3全成就工具箱.exe
# 或
python ds3_achievement_toolbox.py

# 旧版独立项目测试
cd projects\ds3-guaranteed-drop
python -m unittest discover -s tests -v
cd ..\ds3-achievement-guide
python -m unittest discover -s tests -v
```

## 本机已知路径（开发机）

- 游戏：`C:\SteamLibrary\steamapps\common\DARK SOULS III\Game\`（版本 1.15.2）
- 存档：`%APPDATA%\DarkSoulsIII\<SteamID>\DS30000.sl2`
- Steam：`D:\steam`（以注册表 `HKCU\Software\Valve\Steam\SteamPath` 为准）

这些路径只用于本机调试。代码必须自动扫描，不能写死。
