# ds3-achievement-toolbox

全成就指引工具-黑暗之魂3：以**只读成就检测与收集指引**为核心，整合**剧情装备全收集**、**重要物收集**、**游戏内迷你穿透浮窗**、**无边框全屏适配**，以及面向誓约成就缺口的**离线掉落率辅助工具**。最终用户运行独立桌面程序，无需安装 Python。

## 入口

- `dist/DS3AchievementGuide-<版本号>.exe`：独立桌面窗口程序，双击即可运行。当前版本为 `0.0.2` 时文件名为 `DS3AchievementGuide-0.0.2.exe`
- `start_toolbox.bat`：优先启动上述 exe，没有 exe 时回退到 Python 源码。改完源码后不要用它看最新界面，因为 exe 里仍是上次打包时的页面
- `start_dev.bat`：始终用 Python 源码启动，读取当前 `ds3_toolbox/ui/web/` 里的最新页面，不启动已打包 exe
- `build_desktop.bat`：开发机打包独立 exe，文件名携带 `__version__`，图标使用工作区共用 `logo/app.ico`；成就图标与誓约物图标会打进 exe
- `prepare_icons.py`：把 Steam 成就图标、誓约物图标、剧情装备图标和重要道具图标收集到内置资源，供打包携带。物品图标会压到界面显示所需的 160 像素，避免把 512 像素原图打进 exe
- `python ds3_achievement_toolbox.py`：打开统一暗金主窗口
- `python ds3_achievement_toolbox.py --mini`：直接以右上角迷你穿透 HUD 模式启动
- `python ds3_achievement_toolbox.py --tab guide|gear|keys|drop|save|overlay`：启动时直达指定功能页
- `python ds3_achievement_toolbox.py --dump [--all]`：命令行打印当前角色成就缺口
- `python ds3_achievement_toolbox.py --dump-gear [--all]`：命令行打印当前角色剧情装备缺口
- `python ds3_achievement_toolbox.py --dump-keys [--all]`：命令行打印当前角色重要道具缺口
- `python ds3_achievement_toolbox.py drop --inspect|-i <Data0.bdt>|--restore|--list-covenants`：离线掉落助手命令行模式

## 代码地图

- `ds3_toolbox/guide/`：只读成就检测核心（`crypto.py`、`save.py`、`steam.py`、`steam_icons.py`、`catalog.py`、`tracker.py`）
- `ds3_toolbox/gear/`：只读剧情装备收集（目录、存档背包检测、获取说明、获得方式标签、图标解包）
- `ds3_toolbox/keyitems/`：只读重要物收集（目录、背包与关键道具栏、拾取旗标、获取说明、图标解包）
- `ds3_toolbox/guide/flags.py`：只读事件旗标解析，供重要物收集判断已拾取或已上交的道具
- `ds3_toolbox/drop/`：离线掉落率修改器核心（`crypto.py`、`dcx.py`、`bnd4.py`、`param.py`、`item_lot.py`、`locate.py`、`service.py`、`game_icons.py`）
- `ds3_toolbox/covenant_link.py`：成就缺口与 7 种可刷誓约道具的精准映射层（自动计算缺失奖励与建议刷取数量）
- `ds3_toolbox/save_backup.py`：本地存档快照管理（创建备份、重命名、SHA-256 校验、启动保护自动快照、确认后把所选备份覆盖回当前存档；切换存放目录时迁移历史备份）
- `ds3_toolbox/paths.py`：源码与冻结 exe 路径管理（输出与掉落备份写在 exe 同级目录，从 `dist/` 运行时也会回退识别项目根目录 `backup/`；存档备份默认写到系统用户 Documents 下的 `DS3AchievementGuide`）
- `ds3_toolbox/ui/`：暗黑鎏金 WebView2 界面（含轻量 Win32 迷你穿透浮窗与经典 Tk 兜底）
  - `web/`：Edge WebView2 前端资源（`index.html`、`styles.css`、`app.js` 与 `assets/` 原创暗黑魂风横幅及分类图标）
  - `web_bridge.py`：前后端 JSON 桥接控制器（Steam 成就图标、只读分析、离线掉落与悬浮控制 API）
  - `webview_app.py`：WebView2 无边框主窗口壳、共用图标与 Win11 DWM 圆角、独立线程迷你穿透 HUD 与 `F5/F6/F7/F8/F9/F10` 全局热键协同
  - `mini_hud.py`：右上角迷你穿透 HUD（与 WebView2 主窗实时同步）
  - `win32_overlay.py`：HiDPI、Win11 DWM 圆角、鼠标穿透、置顶控制与无边框全屏适配
  - `app.py` / `theme.py` / `widgets.py` / `overview_view.py` / `guide_view.py` / `drop_view.py` / `overlay_view.py`：统一启动入口与无 WebView2 环境下的 Tkinter 兼容兜底（支持 `--legacy-tk`）
- `ds3_toolbox/cli.py`：统一命令行与桌面入口

## 约束

- 成就检测与指引只读取存档，不修改成就进度，不注入进程，不伪造成就。
- 存档备份可在用户确认后，把所选备份覆盖回当前 `DS30000.sl2`。禁止修补存档内容。
- 掉落助手仅修改 `Data0.bdt` 中的 `ItemLotParam` 可重复怪物掉落组，不改宝箱/尸体/剧情/Boss 一次性奖励。
- 掉落助手界面固定提示必须离线。开启必掉时自动备份原版并检测当前文件；用完后恢复原版。命令行仍可生成含 `blockNetworkAccess=1` 的 Mod Engine 配置包。
- 不得把 `Data0.bdt`、`.sl2` 提交进仓库或对外分发。界面用的成就图标和誓约物图标在打包时写入程序资源，随 exe 一起分发；运行时不依赖用户本机 Steam 缓存或游戏文件来显示这些图标。
- 界面、提示、日志与命令行必须支持简体中文、日语、英语。默认跟随系统语言；系统语言不受支持时默认英语。设置页可切换语言并记住选择。
- 版本号初始为 `0.0.1`，定义在 `ds3_toolbox/__init__.py` 的 `__version__`。日常改代码不要自动升版本；仅在用户明确要求发布时手动修改。界面占位文案需与该值保持一致。打包生成的 exe 文件名必须携带该版本号。
- 测试：`python -m unittest discover -s tests -v`
