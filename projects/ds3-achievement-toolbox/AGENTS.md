# ds3-achievement-toolbox

《黑暗之魂 3》全成就工具箱：以**只读成就检测与收集指引**为核心，整合**游戏内迷你穿透浮窗**、**无边框全屏适配**，以及面向誓约成就缺口的**离线掉落率辅助工具**。最终用户运行独立桌面程序，无需安装 Python。

## 入口

- `dist/DS3全成就工具箱.exe`：独立桌面窗口程序，双击即可运行
- `start_toolbox.bat`：优先启动上述 exe，没有 exe 时回退到 Python 源码
- `build_desktop.bat`：开发机打包独立 exe，图标使用工作区共用 `logo/app.ico`
- `python ds3_achievement_toolbox.py`：打开统一暗金工具箱主窗口
- `python ds3_achievement_toolbox.py --mini`：直接以右上角迷你穿透 HUD 模式启动
- `python ds3_achievement_toolbox.py --tab guide|drop|overlay`：启动时直达指定功能页
- `python ds3_achievement_toolbox.py --dump [--all]`：命令行打印当前角色成就缺口
- `python ds3_achievement_toolbox.py drop --inspect|-i <Data0.bdt>|--restore|--list-covenants`：离线掉落助手命令行模式

## 代码地图

- `ds3_toolbox/guide/`：只读成就检测核心（`crypto.py`、`save.py`、`steam.py`、`catalog.py`、`tracker.py`）
- `ds3_toolbox/drop/`：离线掉落率修改器核心（`crypto.py`、`dcx.py`、`bnd4.py`、`param.py`、`item_lot.py`、`locate.py`、`service.py`、`game_icons.py`）
- `ds3_toolbox/covenant_link.py`：成就缺口与 7 种可刷誓约道具的精准映射层（自动计算缺失奖励与建议刷取数量）
- `ds3_toolbox/save_backup.py`：严格只读的本地存档快照管理（命名备份、重命名、SHA-256 校验、启动保护自动快照与策略持久化，绝不覆写游戏原存档）
- `ds3_toolbox/paths.py`：源码与冻结 exe 路径管理（输出、掉落备份与存档备份写在 exe 同级目录，从 `dist/` 运行时也会回退识别项目根目录 `backup/`）
- `ds3_toolbox/ui/`：暗黑鎏金 WebView2 界面（含轻量 Win32 迷你穿透浮窗与经典 Tk 兜底）
  - `web/`：Edge WebView2 前端资源（`index.html`、`styles.css`、`app.js` 与 `assets/` 原创暗黑魂风横幅及分类图标）
  - `web_bridge.py`：前后端 JSON 桥接控制器（43 项成就图标映射、只读分析、离线掉落与悬浮控制 API）
  - `webview_app.py`：WebView2 无边框主窗口壳、共用图标与 Win11 DWM 圆角、独立线程迷你穿透 HUD 与 `F8/F9/F10` 热键协同
  - `mini_hud.py`：右上角迷你穿透 HUD（与 WebView2 主窗实时同步）
  - `win32_overlay.py`：HiDPI、Win11 DWM 圆角、鼠标穿透、置顶控制与无边框全屏适配
  - `app.py` / `theme.py` / `widgets.py` / `overview_view.py` / `guide_view.py` / `drop_view.py` / `overlay_view.py`：统一启动入口与无 WebView2 环境下的 Tkinter 兼容兜底（支持 `--legacy-tk`）
- `ds3_toolbox/cli.py`：统一命令行与桌面入口

## 约束

- 成就检测与指引严格只读，绝不写回 `DS30000.sl2`，不注入进程，不伪造成就。
- 掉落助手仅修改 `Data0.bdt` 副本中的 `ItemLotParam` 可重复怪物掉落组，不改宝箱/尸体/剧情/Boss 一次性奖励。
- 掉落助手界面固定提示必须离线，默认仅生成含 `blockNetworkAccess=1` 的 Mod Engine 配置包。
- 不得把 `Data0.bdt`、`.sl2` 或游戏本体资源提交进仓库或对外分发。掉落工具展示的誓约物图标只在运行时从本机游戏读取，缓存到本地 `output/icon_cache/`。
- 测试：`python -m unittest discover -s tests -v`
