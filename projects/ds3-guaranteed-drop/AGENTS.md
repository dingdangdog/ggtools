# ds3-guaranteed-drop

《黑暗之魂 3》物品必定掉落 Mod 生成器。读取本机 `Data0.bdt`，只改 `ItemLotParam` 掉落权重。最终用户运行独立桌面程序，不需要安装 Python。

## 入口

- `dist/DS3誓约掉落工具.exe`：独立桌面窗口程序，双击即可运行
- `generate_mod.bat`：优先启动上述 exe，没有 exe 时回退到 Python 窗口
- `restore_vanilla.bat`：还原原版 `Data0.bdt`
- `build_desktop.bat`：开发机打包独立 exe，图标使用工作区共用 `logo/app.ico`
- `python ds3_guaranteed_drop.py`：打开桌面窗口
- `python ds3_guaranteed_drop.py --interactive`：命令行交互向导
- `python ds3_guaranteed_drop.py --inspect -i <Data0.bdt>`：只读检查掉率

## 代码地图

- `ds3_drop_mod/crypto.py`：Data0.bdt 的 AES-256-CBC
- `ds3_drop_mod/dcx.py`：DCX 解压/保头重压
- `ds3_drop_mod/bnd4.py`：BND4 解析与原位替换
- `ds3_drop_mod/param.py`：PARAM 表
- `ds3_drop_mod/item_lot.py`：掉落表校验与三种修改模式
- `ds3_drop_mod/locate.py`：自动扫描本机 `Data0.bdt`
- `ds3_drop_mod/paths.py`：源码运行与冻结 exe 的路径
- `ds3_drop_mod/service.py`：检查、生成、安装、还原
- `ds3_drop_mod/gui.py`：暗金桌面窗口
- `ds3_drop_mod/cli.py`：命令行与窗口启动
- `build_desktop.py` / `DS3DropMod.spec`：打包无外部依赖的 Windows 桌面程序
- `tests/test_ds3_drop_mod.py`：单元与端到端测试

## 约束

- 不改世界宝箱、尸体、剧情、Boss 一次性奖励。
- 默认生成 `blockNetworkAccess=1` 的 Mod Engine 配置。
- 默认只生成 Mod 包，不直接改游戏原文件。
- 不把生成后的 `Data0.bdt` 提交或对外分发。
- 最终用户运行 exe 时不需要 Python。只有开发调试和重新打包才需要本机 Python。
- 修改后运行：`python -m unittest discover -s tests -v`
