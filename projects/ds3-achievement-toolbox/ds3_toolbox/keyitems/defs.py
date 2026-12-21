"""Important-item catalog metadata, pickup flags, and trilingual acquisition notes."""

from __future__ import annotations

from typing import Dict, Tuple

CATEGORY_ORDER = ("flask", "ash", "coal", "key", "tome", "quest")

# item_id, category, extra_ids, flags, total_count, dlc
# flags empty means prepare.py fills them from ItemLotParam.
KEYITEM_ROWS: Tuple[dict, ...] = (
    {"item_id": 2141, "category": "flask", "total": 11, "dlc": ""},
    {"item_id": 2143, "category": "flask", "total": 10, "dlc": ""},
    {"item_id": 2107, "category": "ash", "dlc": ""},
    {"item_id": 2108, "category": "ash", "dlc": ""},
    {"item_id": 2109, "category": "ash", "dlc": ""},
    {"item_id": 2110, "category": "ash", "dlc": ""},
    {"item_id": 2111, "category": "ash", "dlc": ""},
    {"item_id": 2112, "category": "ash", "dlc": ""},
    {"item_id": 2113, "category": "ash", "dlc": ""},
    {"item_id": 2114, "category": "ash", "dlc": ""},
    {"item_id": 2115, "category": "ash", "dlc": ""},
    {"item_id": 2116, "category": "ash", "dlc": ""},
    {"item_id": 2146, "category": "ash", "dlc": ""},
    {"item_id": 2147, "category": "ash", "dlc": ""},
    {"item_id": 2148, "category": "ash", "dlc": ""},
    {"item_id": 2149, "category": "ash", "dlc": ""},
    {"item_id": 2150, "category": "ash", "dlc": ""},
    {"item_id": 2151, "category": "ash", "dlc": ""},
    {"item_id": 2152, "category": "ash", "dlc": ""},
    {"item_id": 2154, "category": "ash", "dlc": "dlc1"},
    {"item_id": 2157, "category": "ash", "dlc": "dlc2"},
    {"item_id": 2103, "category": "coal", "dlc": ""},
    {"item_id": 2104, "category": "coal", "dlc": ""},
    {"item_id": 2105, "category": "coal", "dlc": ""},
    {"item_id": 2106, "category": "coal", "dlc": ""},
    {"item_id": 2001, "category": "key", "dlc": ""},
    {"item_id": 2007, "category": "key", "dlc": ""},
    {"item_id": 2008, "category": "key", "dlc": ""},
    {"item_id": 2009, "category": "key", "dlc": ""},
    {"item_id": 2010, "category": "key", "dlc": ""},
    {"item_id": 2012, "category": "key", "dlc": ""},
    {"item_id": 2013, "category": "key", "extra_ids": (2015,), "dlc": ""},
    {"item_id": 2014, "category": "key", "dlc": ""},
    {"item_id": 2155, "category": "key", "dlc": "dlc1"},
    {"item_id": 2119, "category": "tome", "dlc": ""},
    {"item_id": 2120, "category": "tome", "dlc": ""},
    {"item_id": 2144, "category": "tome", "dlc": ""},
    {"item_id": 2145, "category": "tome", "dlc": ""},
    {"item_id": 2127, "category": "tome", "dlc": ""},
    {"item_id": 2128, "category": "tome", "dlc": ""},
    {"item_id": 2129, "category": "tome", "dlc": ""},
    {"item_id": 2130, "category": "tome", "dlc": ""},
    {"item_id": 2131, "category": "tome", "dlc": ""},
    {"item_id": 2132, "category": "tome", "dlc": ""},
    {"item_id": 2133, "category": "tome", "dlc": ""},
    {"item_id": 2134, "category": "tome", "dlc": ""},
    {"item_id": 2140, "category": "tome", "dlc": ""},
    {"item_id": 351, "category": "quest", "dlc": ""},
    {"item_id": 390, "category": "quest", "dlc": ""},
    {"item_id": 2005, "category": "quest", "dlc": ""},
    {"item_id": 2102, "category": "quest", "dlc": ""},
    {"item_id": 2117, "category": "quest", "dlc": ""},
    {"item_id": 2123, "category": "quest", "dlc": "", "name_zh": "薪王柴薪（法兰不死队）", "name_en": "Cinders of a Lord (Abyss Watchers)", "name_ja": "王の薪（深淵の監視者）"},
    {"item_id": 2124, "category": "quest", "dlc": "", "name_zh": "薪王柴薪（艾尔德利奇）", "name_en": "Cinders of a Lord (Aldrich)", "name_ja": "王の薪（アルドリッチ）"},
    {"item_id": 2125, "category": "quest", "dlc": "", "name_zh": "薪王柴薪（巨人尤姆）", "name_en": "Cinders of a Lord (Yhorm)", "name_ja": "王の薪（巨人ヨーム）"},
    {"item_id": 2126, "category": "quest", "dlc": "", "name_zh": "薪王柴薪（孪生王子）", "name_en": "Cinders of a Lord (Twin Princes)", "name_ja": "王の薪（王子たち）"},
    {"item_id": 2135, "category": "quest", "dlc": ""},
    {"item_id": 2137, "category": "quest", "dlc": ""},
    {"item_id": 2138, "category": "quest", "dlc": ""},
    {"item_id": 2139, "category": "quest", "dlc": ""},
    {"item_id": 2142, "category": "quest", "dlc": ""},
    {"item_id": 2153, "category": "quest", "dlc": "dlc1"},
    {"item_id": 2156, "category": "quest", "dlc": "dlc2"},
    {"item_id": 2158, "category": "quest", "dlc": "dlc2"},
    {"item_id": 2159, "category": "quest", "dlc": "dlc2"},
)

GUIDES: Dict[int, Tuple[str, str, str]] = {
    2141: (
        "全游戏共 11 片。墓地、高墙、不死聚落、活祭品之路、幽邃教堂、卡萨斯地下墓地、冷冽谷伊鲁席尔、大书库、伊鲁席尔拟态，以及洛斯里克城相关位置各有分布。交给铁匠安德烈可强化原素瓶。已使用的碎片仍会计入收集。",
        "There are 11 Estus Shards. They are found in Cemetery of Ash, High Wall, Undead Settlement, Road of Sacrifices, Cathedral of the Deep, Catacombs, Irithyll, Grand Archives, the Irithyll mimic, and related Lothric areas. Give them to Andre to reinforce the Estus Flask. Used shards still count as collected.",
        "全部で11個。墓地、ロスリックの高壁、不死街、生贄の道、深みの聖堂、カーサスの地下墓、イルシール、大書庫、イルシールの擬態などにあります。アンドレイに渡すとエスト瓶を強化できます。使用済みでも収集済みとして数えます。",
    ),
    2143: (
        "全游戏共 10 个。不死聚落、活祭品之路、幽邃教堂、卡萨斯地下墓地、烟熏湖、冷冽谷、地下监牢、洛斯里克城、大书库等地可取得。在营火燃烧后会提升原素瓶回复量。已使用的遗骨仍会计入收集。",
        "There are 10 Undead Bone Shards. Find them in Undead Settlement, Road of Sacrifices, Cathedral of the Deep, Catacombs, Smouldering Lake, Irithyll, Irithyll Dungeon, Lothric Castle, and Grand Archives. Burn them at a bonfire to strengthen Estus healing. Used shards still count as collected.",
        "全部で10個。不死街、生贄の道、深みの聖堂、カーサス、燻りの湖、イルシール、地下牢、ロスリック城、大書庫などで入手できます。篝火で焼くとエストの回復量が増えます。使用済みでも収集済みとして数えます。",
    ),
    2107: ("不死聚落篝火「不死聚落」附近，墓地入口的拾取物。交给传火祭祀场侍女后商店会追加商品。", "Near the Undead Settlement bonfire, by the graveyard entrance. Give it to the Shrine Handmaid to expand her shop.", "不死街の篝火近く、墓地入口で拾えます。祭祀場の侍女に渡すと商品が増えます。"),
    2108: ("活祭品之路，教堂前篝火附近的遗体。交给侍女后可购买更多道具。", "Road of Sacrifices, near the Halfway Fortress bonfire. Give it to the Handmaid.", "生贄の道、砦前の篝火付近の遺体。侍女に渡します。"),
    2109: ("幽邃教堂，洛斯里克城方向电梯附近。交给侍女。", "Cathedral of the Deep, near the lift toward Lothric. Give it to the Handmaid.", "深みの聖堂、ロスリック方面のリフト付近。侍女に渡します。"),
    2110: ("卡萨斯地下墓地，吊桥后的区域。交给侍女。", "Catacombs of Carthus, after the drawbridge. Give it to the Handmaid.", "カーサスの地下墓、跳ね橋の先。侍女に渡します。"),
    2111: ("小偷葛雷瑞特死亡后，会在传火祭祀场出现其骨灰。把他送去两次偷窃且不救援时较容易错过。", "Appears at Firelink after Greirat dies. Easy to miss if his scavenging quest is left unfinished.", "グレイラットが死亡すると祭祀場に遺灰が現れます。"),
    2112: ("彼海姆的欧贝克死亡后出现。需先把他救到祭祀场。", "Appears after Orbeck of Vinheim dies. Rescue him first.", "オーベックが死亡すると現れます。先に祭祀場へ呼びます。"),
    2113: ("大沼的柯弭库斯死亡后出现。需先在不死聚落救出他。", "Appears after Cornyx of the Great Swamp dies. Rescue him in Undead Settlement first.", "コルニクスが死亡すると現れます。先に不死街で救出します。"),
    2114: ("卡露拉死亡后出现。需先用狱吏钥匙串救出她。", "Appears after Karla dies. Free her with the Jailer's Key Ring first.", "カルラが死亡すると現れます。先に獄吏の鍵束で救出します。"),
    2115: ("卡利姆的伊莉娜死亡，或她成为防火女后出现。", "Appears after Irina of Carim dies or becomes a Fire Keeper.", "イリーナが死亡するか火防女になると現れます。"),
    2116: ("隆道尔的尤莉雅死亡后出现。需先完成尤艾尔相关流程让她到来。", "Appears after Yuria of Londor dies. She arrives after Yoel's recruitment.", "ユリアが死亡すると現れます。先にヨエル経由で祭祀場に来ます。"),
    2146: ("冷冽谷伊鲁席尔下水道区域。交给侍女。", "Irithyll of the Boreal Valley, sewer area. Give it to the Handmaid.", "イルシールの下水道付近。侍女に渡します。"),
    2147: ("伊鲁席尔地下监牢，巨人附近。交给侍女。", "Irithyll Dungeon, near the giant. Give it to the Handmaid.", "イルシールの地下牢、巨人付近。侍女に渡します。"),
    2148: ("伊鲁席尔地下监牢，牢房区域。交给侍女。", "Irithyll Dungeon, cell area. Give it to the Handmaid.", "イルシールの地下牢、牢屋付近。侍女に渡します。"),
    2149: ("无火祭祀场（无主墓地里的黑暗传火祭祀场），尤艾尔平时所在位置的遗体。尤艾尔在获得五个黑暗印记前死亡，或尤莉雅离开祭祀场后出现。也可直接杀死尤艾尔取得。交给侍女。", "Untended Graves, on the corpse at Yoel's spot in dark Firelink. Appears if Yoel dies before giving five Dark Sigils, or if Yuria leaves the shrine. Killing Yoel also yields it. Give it to the Handmaid.", "火の無い祭祀場（無縁墓地の暗い祭祀場）、ヨエルがいた場所の遺体。ヨエルが暗い穴を五つ渡す前に死ぬか、ユリアが祭祀場を去ると出現します。ヨエルを倒しても入手できます。侍女に渡します。"),
    2150: ("尤利亚线或帕奇相关流程后，帕奇死亡时出现。", "Appears after Patches dies, depending on his questline.", "パッチが死亡すると現れます。"),
    2151: ("古龙顶端相关区域。交给侍女。", "Archdragon Peak. Give it to the Handmaid.", "古竜の頂。侍女に渡します。"),
    2152: ("冷冽谷伊鲁席尔，远处宅邸附近。交给侍女。", "Irithyll, near the distant manor. Give it to the Handmaid.", "イルシール、遠方の邸宅付近。侍女に渡します。"),
    2154: ("阿里安德尔绘画世界。交给侍女。需拥有 DLC。", "Painted World of Ariandel. Give it to the Handmaid. Requires the DLC.", "アリアンデル絵画世界。侍女に渡します。DLCが必要です。"),
    2157: ("环印城，隆道尔老妪相关。交给侍女。需拥有 DLC。", "The Ringed City, related to the old woman of Londor. Give it to the Handmaid. Requires the DLC.", "リングドシティ、ロンドールの老婆関連。侍女に渡します。DLCが必要です。"),
    2103: ("活祭品之路 / 法兰要塞外围。交给铁匠安德烈后可做厚重、锋利、毒等质变。", "Road of Sacrifices / Farron Keep outskirts. Give it to Andre for Heavy, Sharp, and Poison infusions.", "生贄の道／ファランの城塞周辺。アンドレイに渡すと重厚・鋭利・毒派生が可能になります。"),
    2104: ("活祭品之路，结晶老者区域附近。交给安德烈后可做结晶、祝福质变。", "Road of Sacrifices, near Crystal Sage. Give it to Andre for Crystal and Blessed infusions.", "生贄の道、結晶の古老付近。アンドレイに渡すと結晶・祝福派生が可能になります。"),
    2105: ("冷冽谷伊鲁席尔。交给安德烈后可做雷电质变。", "Irithyll of the Boreal Valley. Give it to Andre for Lightning infusion.", "イルシール。アンドレイに渡すと雷派生が可能になります。"),
    2106: ("伊鲁席尔地下监牢 / 罪业之都方向。交给安德烈后可做混沌、黑暗质变。", "Irithyll Dungeon / toward Profaned Capital. Give it to Andre for Chaos and Dark infusions.", "地下牢／罪の都方面。アンドレイに渡すと混沌・闇派生が可能になります。"),
    2001: ("洛斯里克高墙，升降机房间。", "High Wall of Lothric, lift chamber.", "ロスリックの高壁、リフト部屋。"),
    2007: ("不死聚落，救出伊莉娜相关的窗栏钥匙。", "Undead Settlement, used to free Irina.", "不死街。イリーナ救出に使います。"),
    2008: ("伊鲁席尔地下监牢，狱卒掉落或拾取的钥匙串，用于救出卡露拉。", "Irithyll Dungeon. Used to free Karla.", "イルシールの地下牢。カルラ救出に使います。"),
    2009: ("把安葬者骨灰交给传火祭祀场侍女后，可向她购买墓地的钥匙。用于打开不死聚落地下水道的铁门。", "Give Mortician's Ashes to the Shrine Handmaid, then buy the Grave Key. It opens the sewer door in Undead Settlement.", "墓守の遺灰を祭祀場の侍女に渡すと購入できます。不死街の地下水路の扉を開けます。"),
    2010: ("不死聚落，监牢钥匙。", "Undead Settlement cell key.", "不死街の牢の鍵。"),
    2012: ("伊鲁席尔地下监牢，古老监牢钥匙。", "Irithyll Dungeon old cell key.", "地下牢の古牢の鍵。"),
    2013: ("传火祭祀场侍女出售，售价 20000 魂。杀死伊莉娜也会掉落。用于打开祭祀场后方钟塔。已使用的钥匙仍会计入收集。", "Sold by the Shrine Handmaid for 20,000 souls, or dropped by Irina of Carim. Opens the bell tower behind Firelink. A used key still counts as collected.", "祭祀場の侍女が20000ソウルで販売。イリーナを倒しても入手できます。使用済みでも収集済みとして数えます。"),
    2014: ("洛斯里克城，黑手哥德希尔特掉落。用于打开大书库。", "Dropped by Black Hand Gotthard in Lothric Castle. Opens the Grand Archives.", "ロスリック城のゴットハルトが落とします。大書庫の鍵です。"),
    2155: ("阿里安德尔绘画世界，维赫勒相关。需拥有 DLC。", "Painted World of Ariandel, related to Sir Vilhelm. Requires the DLC.", "アリアンデル。ヴィルヘルム関連。DLCが必要です。"),
    2119: ("不死聚落。交给伊莉娜后可学习卡利姆奇迹。", "Undead Settlement. Give it to Irina for Carim miracles.", "不死街。イリーナに渡すとカリムの奇跡を学べます。"),
    2120: ("洛斯里克城。交给伊莉娜。", "Lothric Castle. Give it to Irina.", "ロスリック城。イリーナに渡します。"),
    2144: ("幽邃教堂。交给卡露拉，不要交给伊莉娜。", "Cathedral of the Deep. Give it to Karla, not Irina.", "深みの聖堂。カルラに渡します。イリーナには渡さないでください。"),
    2145: ("隆道尔相关。交给卡露拉。", "Londor-related. Give it to Karla.", "ロンドール関連。カルラに渡します。"),
    2127: ("活祭品之路大螃蟹附近。交给柯弭库斯。", "Road of Sacrifices, near the giant crab. Give it to Cornyx.", "生贄の道の大蟹付近。コルニクスに渡します。"),
    2128: ("卡萨斯地下墓地入口桥下。交给柯弭库斯。", "Catacombs entrance, under the bridge. Give it to Cornyx.", "カーサス地下墓入口の橋下。コルニクスに渡します。"),
    2129: ("烟熏湖老王前室。交给柯弭库斯。", "Smouldering Lake, Old King's Antechamber. Give it to Cornyx.", "燻りの湖、老王の前室。コルニクスに渡します。"),
    2130: ("烟熏湖恶魔遗迹深处。交给卡露拉。", "Smouldering Lake demon ruins. Give it to Karla.", "燻りの湖のデーモン遺跡。カルラに渡します。"),
    2131: ("卡萨斯地下墓地，沃尼尔Boss房附近。交给卡露拉。", "Catacombs, near Wolnir. Give it to Karla.", "カーサス、ウォルニール付近。カルラに渡します。"),
    2132: ("法兰要塞，城塞大门附近。交给欧贝克。", "Farron Keep, near Keep Ruins. Give it to Orbeck.", "ファランの城塞。オーベックに渡します。"),
    2133: ("伊鲁席尔地下监牢。交给欧贝克。", "Irithyll Dungeon. Give it to Orbeck.", "イルシールの地下牢。オーベックに渡します。"),
    2134: ("大书库。交给欧贝克。", "Grand Archives. Give it to Orbeck.", "大書庫。オーベックに渡します。"),
    2140: ("伊鲁席尔地下监牢。交给欧贝克。", "Irithyll Dungeon. Give it to Orbeck.", "イルシールの地下牢。オーベックに渡します。"),
    351: ("传火祭祀场外，英雄墓地附近。用于返回祭祀场。", "Outside Firelink, near the Cemetery of Ash path. Used to return to the shrine.", "祭祀場の外、墓地方面。祭祀場へ戻る際に使います。"),
    390: ("把防火女的眼眸交给防火女后，可在后续流程中取得被污染的防火女灵魂。", "Available after giving the Eyes of a Fire Keeper to the Fire Keeper, depending on the ending path.", "火防女の瞳を渡した後、エンディング分岐で入手できる場合があります。"),
    2005: ("击败幽邃主教群后获得，用于进入幽邃教堂深处。", "Obtained after the Deacons of the Deep. Used to enter the Cathedral depths.", "深みの主教たち撃破後に入手。聖堂奥へ進むために使います。"),
    2102: ("舞娘Boss前，艾玛相关流程。用于前往洛斯里克城。", "Related to Emma before the Dancer. Used to reach Lothric Castle.", "踊り子前、エマ関連。ロスリック城へ行くために使います。"),
    2117: ("击败舞娘后与艾玛对话获得，交给洛斯里克城方向。", "Obtained from Emma after the Dancer.", "踊り子撃破後、エマから入手します。"),
    2123: ("击败法兰不死队后获得。放到传火祭祀场的薪王座上。", "Obtained after the Abyss Watchers. Place it on a Firelink throne.", "深淵の監視者撃破後に入手し、祭祀場の玉座に置きます。"),
    2124: ("击败艾尔德利奇后获得。放到薪王座上。", "Obtained after Aldrich. Place it on a throne.", "アルドリッチ撃破後に入手し、玉座に置きます。"),
    2125: ("击败巨人尤姆后获得。放到薪王座上。", "Obtained after Yhorm. Place it on a throne.", "巨人ヨーム撃破後に入手し、玉座に置きます。"),
    2126: ("击败孪生王子后获得。放到薪王座上。", "Obtained after the Twin Princes. Place it on a throne.", "王子たち撃破後に入手し、玉座に置きます。"),
    2135: ("击败咒蚀大树后获得。交给鲁道斯可进行灵魂炼成。", "Obtained after the Curse-rotted Greatwood. Give it to Ludleth to transpose souls.", "呪腹の大樹撃破後に入手。ルドレスに渡すとソウル錬成ができます。"),
    2137: ("击败伊古恩后插入传火祭祀场。也可在无火祭祀场再次取得。", "Obtained after Iudex Gundyr and placed in Firelink. Can also be taken in the Untended Graves shrine.", "グンダ撃破後に祭祀場へ差します。火の無い祭祀場でも入手できます。"),
    2138: ("无火祭祀场的防火女相关拾取。交给现任防火女可开启熄火结局。", "Found with the Fire Keeper in Untended Graves. Give them to the shrine Fire Keeper for the End of Fire ending.", "火の無い祭祀場で拾い、祭祀場の火防女に渡すと火を継がない終わりに進めます。"),
    2139: ("隆道尔婚礼流程中获得。", "Obtained during the Londor wedding rite.", "ロンドールの結婚の儀で入手します。"),
    2142: ("霍克伍德相关。击败法兰不死队后与他对话可获得。", "Obtained from Hawkwood after the Abyss Watchers.", "深淵の監視者撃破後、ホークウッドから入手します。"),
    2153: ("阿里安德尔绘画世界，冠军的墓地相关。需拥有 DLC。", "Painted World of Ariandel, Champion's Gravetender area. Requires the DLC.", "アリアンデル、王者の墓関連。DLCが必要です。"),
    2156: ("环印城。需拥有 DLC。", "The Ringed City. Requires the DLC.", "リングドシティ。DLCが必要です。"),
    2158: ("击败奴隶骑士盖尔后获得。需拥有 DLC。", "Obtained after Slave Knight Gael. Requires the DLC.", "奴隷騎士ゲール撃破後に入手。DLCが必要です。"),
    2159: ("教堂之枪誓约达到等级 1 后获得，需向祭坛奉献 10 个费莲诺尔枪饰。需拥有 DLC。", "Spears of the Church rank 1 reward after offering 10 Filianore's Spear Ornaments. Requires the DLC.", "教会の槍のランク1報酬。フィリアノールの槍飾りを10個捧げる必要があります。DLCが必要です。"),
}

# Flags that ItemLotParam does not record, or records incorrectly.
EXTRA_FLAGS = {
    2013: (50006160, 54000180, 54000190),  # Irina drop, tower Estus Shard, Fire Keeper Soul
    2159: (6831,),  # Spears of the Church rank 1
    # Shop visibility flags stay on after ashes are given to the Handmaid.
    2107: (70000100,),  # Mortician's Ashes
    2108: (70000101,),  # Dreamchaser's Ashes
    2109: (70000102,),  # Paladin's Ashes
    2110: (70000103,),  # Grave Warden's Ashes
    2146: (70000104,),  # Excrement-covered Ashes
    2147: (70000105,),  # Prisoner Chief's Ashes
    2148: (70000106,),  # Xanthous Ashes
    2149: (70000107,),  # Hollow's Ashes
    2151: (70000108,),  # Dragon Chaser's Ashes
    2152: (70000109,),  # Easterner's Ashes
    2111: (70000110,),  # Greirat's Ashes
    2112: (70000111,),  # Orbeck's Ashes
    2113: (70000112,),  # Cornyx's Ashes
    2114: (70000113,),  # Karla's Ashes
    2115: (70000114,),  # Irina's Ashes
    2150: (70000115,),  # Patches' Ashes
    2116: (70000116,),  # Yuria's Ashes
    2154: (70000120,),  # Captain's Ashes
    2157: (70000121,),  # Old Woman's Ashes
}

# Quantity-1 shop stock flags. DS3 stores the sold count as an event value,
# so prepare.py expands each base flag into an 8-bit window.
SHOP_STOCK_FLAGS = {
    2009: 74001090,  # Grave Key
    2013: 74001020,  # Tower Key
}


def guide_for(item_id: int) -> Tuple[str, str, str]:
    return GUIDES.get(
        item_id,
        (
            "按剧情推进拾取或交给对应 NPC。已使用或已上交的重要道具仍会计入收集。",
            "Pick it up during the story or give it to the related NPC. Used or handed-in key items still count as collected.",
            "ストーリー進行で拾うか、対応するNPCに渡します。使用済み・納品済みでも収集済みとして数えます。",
        ),
    )
