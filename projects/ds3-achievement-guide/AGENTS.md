# ds3-achievement-guide

《黑暗之魂 3》全成就游戏内指引。只读解析 `DS30000.sl2` 与 Steam 成就缓存，用悬浮窗展示进度和收集缺口。最终用户运行独立桌面程序，不需要安装 Python。

## 入口

- `dist/DS3全成就指引.exe`：独立桌面窗口程序，双击即可运行
- `start_guide.bat`：优先启动上述 exe，没有 exe 时回退到 Python 源码
- `build_desktop.bat`：开发机打包独立 exe，图标使用工作区共用 `logo/app.ico`
- `python ds3_achievement_guide.py`：默认打开侧边暗金悬浮抽屉
- `python ds3_achievement_guide.py --mini`：直接以右上角迷你穿透 HUD 模式启动
- `python ds3_achievement_guide.py --dump`：命令行打印当前角色缺口

## 代码地图

- `ds3_guide/crypto.py`：存档 AES-128-CBC 解密
- `ds3_guide/save.py`：SL2 / BND4 解析、角色摘要、物品扫描、肢体动作表（`GestureGameData`）与周目数解析
- `ds3_guide/steam.py`：定位 Steam，解析 `UserGameStats*_374320.bin`
- `ds3_guide/catalog.py`：43 成就与收集品目录、中文名、获取方法及肢体动作槽位映射（`0..32`）
- `ds3_guide/tracker.py`：把存档、Steam、目录合成进度报告
- `ds3_guide/win32_overlay.py`：HiDPI、Win11 DWM 圆角、鼠标穿透（`WS_EX_TRANSPARENT`）、不抢焦点（`WS_EX_NOACTIVATE`）与游戏无边框全屏切换
- `ds3_guide/overlay.py`：双模式暗金悬浮窗（侧边展开抽屉 ↔ 右上角迷你穿透 HUD），支持 `F8`/`F9`/`F10` 全局热键
- `ds3_guide/cli.py`：命令行；窗口版 exe 的 `--dump` 会对接终端输出
- `build_desktop.py` / `DS3AchievementGuide.spec`：打包无外部依赖的 Windows 桌面程序

## 约束

- 只读。复制存档到内存解密，不写回 `DS30000.sl2`。
- 收集判定同时扫描参数 ID（如 `0x4013D620`）和背包编码 ID（法术 `0xB013D620`，戒指 `0xA0004E20`）。
- 肢体动作通过结构遍历 + 41 项签名校验定位存档中的 `GestureGameData` 表（`0xA4` 字节），读取前 33 项 `bit 0` 解锁状态。
- Steam 成就是否解锁以本机缓存为准。存档只能说明当前是否持有或学会。
- 存档通常在休息营火或退出时写入。提示玩家休息后再看最新缺口。
- 最终用户运行 exe 时不需要 Python。只有开发调试和重新打包才需要本机 Python。
- 测试：`python -m unittest discover -s tests -v`
