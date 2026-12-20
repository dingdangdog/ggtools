# 黑暗之魂 3（Dark Souls III）物品必定掉落 Mod 生成器

专为《黑暗之魂 3》（PC / Steam 版）打造的 **物品 100% 必定掉落 Mod 生成器**，特别针对刷誓约道具（**约定之证、枷锁脊椎骨、太阳徽章、狼血剑草、人心沉淀物、发青舌头、费莲诺尔枪饰**）爆率极低的问题设计。

- **独立桌面程序**：最终用户双击 `dist\DS3誓约掉落工具.exe` 即可使用，不需要安装 Python。开发调试仍可运行源码。在 Windows 上自动调用系统原生 `bcrypt.dll` 进行硬件加速加解密。
- **原位无损修改**：只修改原版 `Data0.bdt` 中 `ItemLotParam` 掉落表的概率权重，不破坏任何其他参数、哈希表、世界宝箱、剧情任务奖励或 Boss 掉落，且**绝不修改游戏原文件**。
- **自带二次校验**：生成完毕后会自动对输出的 `Data0.bdt` 执行完整解密 → 解压 → 结构自检，确保文件完全合法可用。
- **安全防封设计**：默认生成配合 **DS3 Mod Engine** 使用的目录结构与配置（默认开启 `blockNetworkAccess=1` 强制离线），刷完后删掉 Mod 即可安全回归原版。

---

## 目录

1. [重要防封号安全须知（必读）](#1-重要防封号安全须知必读)
2. [支持的誓约道具与掉落怪物一览](#2-支持的誓约道具与掉落怪物一览)
3. [三种掉落模式说明](#3-三种掉落模式说明)
4. [快速开始：一键生成与安装（图文步骤）](#4-快速开始一键生成与安装)
5. [进阶命令行用法](#5-进阶命令行用法)
6. [刷完誓约后如何彻底卸载并安全恢复联机](#6-刷完誓约后如何彻底卸载并安全恢复联机)
7. [实现原理与安全校验机制](#7-实现原理与安全校验机制)
8. [常见问题 FAQ](#8-常见问题-faq)
9. [项目目录结构与自测](#9-项目目录结构与自测)

---

## 1. 重要防封号安全须知（必读）

> **警告**：《黑暗之魂 3》的官方服务器会检测 `Data0.bdt` 参数文件是否被修改。**切勿在挂着 Mod 的状态下连接官方在线服务器**，否则账号会被软封号（Softban，进入“小黑屋”服务器）。

请务必遵守以下 **3 条黄金安全规则**：

1. **使用 Mod Engine 并保持离线**：本工具默认生成的 `modengine.ini` 已设置 `blockNetworkAccess=1`，会在启动时强制断开游戏与官方服务器的连接，防止误联网。
2. **刷誓约前先备份存档**：黑魂 3 存档位置为 `%APPDATA%\DarkSoulsIII\`（在文件资源管理器地址栏粘贴该路径即可打开），建议先复制一份备份。
3. **刷完誓约后正常通过合法途径获得道具**：本 Mod 仅提高合法刷怪的掉落概率（不会凭空刷出非法物品或篡改属性），刷够 30 个后**彻底移除 Mod 文件再重新联网**，存档是干净的（为最稳妥起见，推荐保持单次掉落数量为默认的 `1`）。

---

## 2. 支持的誓约道具与掉落怪物一览

本工具内置了黑魂 3 全部 **7 种可刷誓约供品**（均位于 `EquipParamGoods`，分类值 `0x40000000`）：

| 代号（参数名） | 物品 ID (Dec / Hex) | 誓约道具名称 | 推荐刷取地点与怪物 | 所属誓约 |
| :--- | :--- | :--- | :--- | :--- |
| `concord` | `372` (`0x174`) | **约定之证** *(Proof of a Concord Kept)* | 亚诺尔隆德篝火前楼梯 —— **银骑士** | 暗月之剑 / 青教守护者 |
| `shackle` | `374` (`0x176`) | **枷锁脊椎骨** *(Vertebra Shackle)* | 卡萨斯地下墓地篝火附近 —— **红眼骷髅剑士** | 累积者 |
| `sunlight` | `375` (`0x177`) | **太阳徽章** *(Sunlight Medal)* | 洛斯里克城第一个篝火 —— **洛斯里克骑士** | 太阳战士 |
| `swordgrass` | `366` (`0x16E`) | **狼血剑草** *(Wolf's Blood Swordgrass)* | 要塞遗迹篝火背后桥上 —— **3 只法兰咕噜** | 法兰守卫 |
| `dregs` | `367` (`0x16F`) | **人心沉淀物** *(Human Dregs)* | 教宗沙力万后院 / 亚诺尔隆德 —— **幽邃主教** | 吞噬神明的守护人 |
| `tongue` | `373` (`0x175`) | **发青舌头** *(Pale Tongue)* | 法兰要塞外围篝火 —— **2 只吸魂鬼** | 罗莎莉亚的指头 |
| `ornament` | `379` (`0x17B`) | **费莲诺尔枪饰** *(Filianore's Spear Ornament)* | DLC2 环印城 —— **环印骑士** | 教会之枪 *(非全成就必需)* |

> **小提示**：即使你现在完全不戴贪婪金蛇戒指、宝箱头（贪欲者的烙印）、结晶老者刺剑，也不捏硬币，装上本 Mod 后上述怪物依然是 **100% 必掉**，刷满 30 个只需要杀 30 只怪（大约 5 分钟即可搞定）！

---

## 3. 三种掉落模式说明

| 模式名 | 适用场景 | 具体效果 |
| :--- | :--- | :--- |
| `covenant` **（默认推荐）** | **只想安心刷誓约道具** | 仅修改包含目标誓约道具的可重复怪物掉落组，将其权重设为 `1000`、同组空掉落与其他杂项设为 `0`。普通小怪的装备、楔形石等保持原版爆率。 |
| `all` | **既刷誓约又想全图必掉** | 移除全游戏所有可重复怪物掉落组的“空掉落”；若某个掉落组同时包含誓约道具和其他物品，优先保证 **100% 掉誓约道具**。 |
| `all-fair` | **想刷武器/防具/楔形石** | 仅清除所有可重复怪物掉落组的“空掉落”（`Nothing` 权重置 `0`），**保留原版各物品之间的相对概率比例**。所有有掉落表的怪物每次击杀必掉东西。 |

---

## 4. 快速开始：一键生成与安装

### 第一步：准备环境

1. 最终用户不需要安装 Python。直接使用 `dist\DS3誓约掉落工具.exe`。若还没有 exe，开发机先运行 `build_desktop.bat`。
2. 下载 **Dark Souls III Mod Engine**（用于无损外挂加载 Mod，不需要覆盖原游戏文件）：
   - 在 Nexus Mods 搜索 **Dark Souls 3 Mod Engine**（作者 Katalash），或在 GitHub 搜索 `soulsmods/ModEngine` 下载最新 Release。
   - 解压后只需要其中的 **`dinput8.dll`** 文件。

### 第二步：一键生成你的 Mod 文件

为什么需要从你本机游戏读取 `Data0.bdt`？因为 `Data0.bdt` 属于游戏本体受版权保护的数据文件，且不同游戏版本/补丁（如 v1.15 / v1.15.2）可能存在差异。直接基于你本机的 `Data0.bdt` 原位生成，能 **100% 适配你的游戏版本**，且绝不改动原文件。

**操作方法（任选其一）：**

- **方式 A（推荐）**：双击 **`dist\DS3誓约掉落工具.exe`** 或 **`generate_mod.bat`**，在窗口里确认路径、模式后生成。
- **方式 B（拖放运行）**：把 `Game\Data0.bdt` 拖到 **`generate_mod.bat`** 上，窗口会预填该路径。

生成成功后，本文件夹内会出现 `output\` 目录，包含 3 个内容：

```text
output/
├── mod/
│   └── Data0.bdt        <-- 已修改好的 100% 掉落参数文件
├── modengine.ini        <-- 已配置好断网防封号的 Mod Engine 配置
└── patch_report.txt     <-- 详细修改日志（列出每一行修改前后的掉率）
```

### 第三步：安装到游戏目录（推荐：Mod Engine 无损方式）

1. 在 Steam 中右键《DARK SOULS III》→ **管理** → **浏览本地文件**，进入 **`Game`** 文件夹（能看到 `DarkSoulsIII.exe` 和原版 `Data0.bdt` 的那个目录）。
2. 将以下 **3 项** 复制到 `Game` 文件夹中：
   - 从 Mod Engine 下载的 **`dinput8.dll`**
   - 本工具生成的 **`output\modengine.ini`**
   - 本工具生成的 **`output\mod`** 整个文件夹（里面包含修改后的 `Data0.bdt`）

复制完成后，`Game` 文件夹的关键结构应如下所示：

```text
DARK SOULS III/Game/
├── DarkSoulsIII.exe
├── Data0.bdt               <-- 原版文件，完好无损！
├── dinput8.dll             <-- Mod Engine 加载器
├── modengine.ini           <-- Mod Engine 配置（已自动开启断网保护）
└── mod/
    └── Data0.bdt           <-- Mod 覆盖文件（游戏运行时优先读取它）
```

3. 直接从 Steam 启动游戏即可！进入游戏标题界面时你会看到“处于离线模式”（说明 `blockNetworkAccess=1` 保护已生效），去亚诺尔隆德砍一只银骑士，即可看到 100% 掉落约定之证！

> **备选方式（不装 Mod Engine，仅限单机离线玩家）**：
> 如果你完全不联机且不想下载 Mod Engine，也可以先将游戏 `Game\Data0.bdt` 重命名为 `Data0.bdt.bak` 做好备份，再把 `output\mod\Data0.bdt` 复制过去替换，并在 Steam **离线模式**下启动游戏。刷完后删除修改版并把 `Data0.bdt.bak` 改回 `Data0.bdt` 即可。*(仍强烈推荐使用 Mod Engine，卸载更干净安全。)*

---

## 5. 进阶命令行用法

如果你习惯使用终端 / PowerShell，可直接运行 `ds3_guaranteed_drop.py`：

```powershell
# 1. 查看内置的 7 种誓约道具代号与 ID
python ds3_guaranteed_drop.py --list-covenants

# 2. 只读分析你游戏原版 Data0.bdt 里当前各誓约道具的真实掉率（不生成文件）
python ds3_guaranteed_drop.py --inspect -i "C:\Program Files (x86)\Steam\steamapps\common\DARK SOULS III\Game\Data0.bdt"

# 3. 生成“仅誓约道具 100% 必掉” Mod（默认模式）
python ds3_guaranteed_drop.py -i "D:\SteamLibrary\steamapps\common\DARK SOULS III\Game\Data0.bdt" -o .\output -m covenant

# 4. 生成“全物品 100% 必掉（誓约优先）” Mod
python ds3_guaranteed_drop.py -i "D:\SteamLibrary\steamapps\common\DARK SOULS III\Game\Data0.bdt" -o .\output -m all

# 5. 生成“全物品 100% 必掉（保留原权重比例）” Mod（适合刷武器/防具）
python ds3_guaranteed_drop.py -i "D:\SteamLibrary\steamapps\common\DARK SOULS III\Game\Data0.bdt" -o .\output -m all-fair

# 6. 只改某几种誓约道具（例如只改约定之证与枷锁脊椎骨）
python ds3_guaranteed_drop.py -i "D:\...\Game\Data0.bdt" -m covenant -c concord,shackle

# 7. 调整单次掉落数量（例如杀 1 只银骑士直接掉 5 个约定之证，6 只刷满 30 个）
#    注：保持默认 1 最贴近原版体验，改数量建议不超过 30
python ds3_guaranteed_drop.py -i "D:\...\Game\Data0.bdt" -m covenant -q 5

# 8. 额外指定其他消耗品/强化材料 Goods ID 必定掉落（例如楔形石块/楔形石大碎片）
python ds3_guaranteed_drop.py -i "D:\...\Game\Data0.bdt" -m covenant --extra-goods 1000,1001
```

---

## 6. 刷完誓约后如何彻底卸载并安全恢复联机

当你刷齐所有誓约道具并交完誓约、拿到全成就所需的戒指/法术/奇迹/咒术后：

1. 正常保存并退出游戏。
2. 打开 `DARK SOULS III\Game\` 目录，删除以下 3 项：
   - `dinput8.dll`
   - `modengine.ini`
   - `mod` 文件夹
3. （可选）在 Steam 中右键黑魂 3 → **属性** → **已安装文件** → **验证游戏文件的完整性**，确认原版文件全部无损。
4. 重新启动游戏，即可安全恢复联机模式！

---

## 7. 实现原理与安全校验机制

《黑暗之魂 3》的全部敌人掉落表存放在 `Game\Data0.bdt` 参数包中，其内部封装层次为：

```text
Data0.bdt
 └── AES-256-CBC 加密（前 16 字节为 IV，固定密钥 ds3#jn/8_7(rsY9pg55GFN7VFL#+3n/)）
      └── DCX (DFLT / zlib) 压缩容器
           └── BND4 归档容器（包含全部 .param 参数表）
                └── ItemLotParam.param（结构类型 ITEMLOT_PARAM_ST）
                     └── 每行 8 个槽位：lotItemId01..08 / lotItemCategory01..08 / lotItemBasePoint01..08
```

本工具的处理流程与保护机制：

1. **自动识别填充模式**：解密后通过 DCX 头的 `uncompressed_size` / `compressed_size` 精确定位尾部填充（PKCS7 或 Zero Padding），重加密时原样复现。
2. **保头重压与原位替换**：
   - `DCX` 头部原封不动保留，仅更新解压前后长度。
   - `ItemLotParam.param` 修改权重后字节长度**完全不变**，因此在 `BND4` 内执行**原位字节替换**——归档内所有其他 `.param` 文件、文件名表、哈希表均保持 **bit-for-bit 零改动**。
3. **多重防误伤规则**：
   - 修改前严格校验 `PARAM` 类型名必须为 `ITEMLOT_PARAM_ST`、行宽必须在合法范围（`148..176` 字节）、抽样槽位分类值必须 >= 95% 属于黑魂 3 合法枚举，否则直接中止不写文件。
   - 自动跳过所有 `getItemFlagId > 0` 或槽位事件标志 `> 0` 的行，**绝不修改世界尸体拾取、宝箱、NPC 剧情与 Boss 一次性奖励**。
   - 自动跳过原本 `basePoint == 0` 的未启用/废案行，避免激活异常掉落。
4. **回环校验**：加密写出前在内存中重新执行完整 `解密 → 解压 → 解析 → 结构验证`，确保输出的 `Data0.bdt` 100% 合法可读。

---

## 8. 常见问题 FAQ

**Q1：装完进游戏发现掉落率没变？**
- 检查 `dinput8.dll`、`modengine.ini`、`mod\Data0.bdt` 是否都放在 **`Game` 文件夹**（与 `DarkSoulsIII.exe` 同级），而不是外层的 `DARK SOULS III` 目录。
- 确认 `modengine.ini` 中 `useModOverrideDirectory=1`、`modOverrideDirectory="\mod"`、`loadLooseParams=0`。
- 打开 `output\patch_report.txt`，确认其中列出了修改的誓约道具行数（如果为 0，说明你输入的可能不是原版 `Data0.bdt`）。

**Q2：我已经在用其他大型 Mod（如余烬 Cinders / 融合 Convergence）了，能叠加吗？**
- 可以！直接把该大型 Mod 目录里的 `Data0.bdt` 拖到 `generate_mod.bat` 上生成，再把生成的 `Data0.bdt` 放回该 Mod 的目录（注意先备份原 Mod 的 `Data0.bdt`）。

**Q3：为什么银骑士掉约定之证的同时，还会偶尔掉银骑士套装或楔形石？**
- 这是黑魂 3 原版机制：一个敌人可以同时挂多个**连续的 `ItemLotParam` 掉落行**（例如第 1 行算装备、第 2 行算楔形石、第 3 行算约定之证），引擎会依次独立判定每一行。在默认 `covenant` 模式下，第 3 行必定掉落约定之证（100%），而第 1/2 行保持原版概率互不干扰。

**Q4：会影响 Steam 成就解锁吗？**
- **不会**！离线模式下刷齐誓约道具、提交誓约拿齐戒指/奇迹/咒术/法术依然正常触发 Steam 成就（建议在 Steam 在线但游戏内处于 Mod Engine 断网离线状态，或在卸载 Mod 恢复联机后进入游戏触发同步）。

**Q5：为什么不能直接把改好的 `Data0.bdt` 打包发出来？**
- `Data0.bdt` 包含游戏完整的数值参数表，属于 FromSoftware / Bandai Namco 的游戏本体版权文件，且不同游戏补丁版本内容略有差异。由你在本机基于正版 `Data0.bdt` 一键生成既合法合规，又能 100% 兼容你的游戏版本。

---

## 9. 项目目录结构与自测

```text
.
├── README.md                  # 本文档
├── generate_mod.bat           # Windows 双击 / 拖放一键生成脚本
├── ds3_guaranteed_drop.py     # 命令行主入口
├── mod_template/
│   └── modengine.ini          # 预配置的 Mod Engine 防封号配置模板
├── ds3_drop_mod/
│   ├── crypto.py              # AES-256-CBC（Windows bcrypt.dll 硬件加速 + 纯 Python 回退）
│   ├── dcx.py                 # FromSoftware DCX 解压与保头重压缩
│   ├── bnd4.py                # BND4 归档解析与原位无损替换
│   ├── param.py               # PARAM 二进制表解析（支持 64-bit LongDataOffset）
│   ├── item_lot.py            # ItemLotParam 结构校验、誓约表与三种修改策略
│   └── cli.py                 # 交互式向导、Steam 路径自动扫描与 CLI
└── tests/
    └── test_ds3_drop_mod.py   # 单元测试与端到端校验（含 NIST AES-256-CBC 官方测试向量）
```

运行自带的单元测试套件：

```powershell
python -m unittest discover -s tests -v
```
