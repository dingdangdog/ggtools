# 游戏模组工作区

统一管理游戏类小项目。当前主推合并后的《黑暗之魂 3》全成就工具箱。

## 主项目

### 黑暗之魂 3 · 全成就工具箱（推荐）

路径：[`projects/ds3-achievement-toolbox`](projects/ds3-achievement-toolbox)

围绕「成就检测 → 缺失指引 → 辅助完成」设计的统一桌面工具箱，整合了全成就只读指引、迷你穿透 HUD、无边框全屏适配，以及面向誓约缺口的离线掉落率助手。最终用户可直接运行独立桌面程序，无需安装 Python。

启动：

```powershell
cd projects\ds3-achievement-toolbox
.\dist\DS3全成就工具箱.exe
```

也可以双击 `start_toolbox.bat`。若还没有 exe，先运行 `build_desktop.bat`。工作区内所有桌面程序打包后都使用 `logo/app.ico` 作为 exe 图标。

- 游戏中按 `F8` 切换完整工具箱 / 右上角迷你穿透 HUD，`F9` 切换穿透锁定与解锁拖动，`F10` 隐藏或恢复。
- 成就总览与指引严格只读；使用「掉落助手」修改掉率时必须离线，刷完后点击「还原原版」再恢复联机。

## 旧版独立项目（已整合）

- [`projects/ds3-achievement-guide`](projects/ds3-achievement-guide)：旧版独立全成就指引
- [`projects/ds3-guaranteed-drop`](projects/ds3-guaranteed-drop)：旧版独立誓约物必定掉落生成器（保留原备份目录）

## 给 AI 的说明

请先阅读根目录 [`AGENTS.md`](AGENTS.md)。
