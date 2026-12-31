"""历史生成器：v3 初版 203 颗（读取已退役的 hero-cards.js / extra-cards.js）。

当前唯一真源为 scripts/atlas-roster.csv，v3.1 调整用 scripts/patch_roster_210.py（210 颗）。
本脚本仅作留档，不再参与构建。
"""

数据优先级：旧卡复用文案 → 星野笔记 astro.json → HYG catalog-bright.json 估算。
质量统一以 kg 展示（massKg + massText），异常值（如星系团 ~1e66 kg）一律剔除。
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASTRO = Path(r"C:\Users\99432\code\WorkBuddy_workspace\mkdocs-blog\docs\data")
CATS = {
    "moon": ("天然卫星", "common", "簇拥行星的岩石与冰质伙伴", "#a8c6e8"),
    "planet": ("行星 & 矮行星", "common", "环绕太阳运行的球形世界", "#5fd0c0"),
    "star": ("恒星", "rare", "自己发光发热的炽热星球", "#ffd166"),
    "black_hole": ("黑洞", "legendary", "连光都无法逃逸的时空深渊", "#b794ff"),
    "nebula": ("星云", "rare", "恒星诞生的气体与尘埃摇篮", "#ff8fd1"),
    "galaxy": ("星系", "epic", "亿万恒星汇聚的岛屿宇宙", "#7cc7ff"),
    "structure": ("大尺度结构", "legendary", "宇宙网与可观测视界", "#ffb478"),
}
RARITY = {"common": "普通", "rare": "稀有", "epic": "史诗", "legendary": "传说"}
SITE = "https://astro-blog-eqt.pages.dev"
LY = 9.4607e12


def load_old():
    out = {}
    for fn in ("hero-cards.js", "extra-cards.js"):
        s = (ROOT / fn).read_text(encoding="utf8")
        key = "HERO_CARDS" if "hero" in fn else "EXTRA_CARDS"
        arr = json.loads(re.search(r"window\." + key + r"\s*=\s*(\[.*?\])\s*;", s, re.S).group(1))
        for c in arr:
            out[c["name"]] = c
    return out


OLD = load_old()
ASTRO_OBJS = {x["id"]: x for x in json.loads((ASTRO / "astro.json").read_text(encoding="utf8"))["objects"]}
ASTRO_BY_NAME = {x["name"]: x for x in ASTRO_OBJS.values()}
HYG = {x["proper"]: x for x in json.loads((ASTRO / "catalog-bright.json").read_text(encoding="utf8"))["stars"] if x.get("proper")}

MOON_NAME = {
    "phobos": "火卫一福波斯", "deimos": "火卫二得摩斯",
    "io": "木卫一伊奥", "europa": "木卫二欧罗巴", "ganymede": "木卫三盖尼米德", "callisto": "木卫四卡利斯托",
    "amalthea": "木卫五阿玛尔忒亚", "himalia": "木卫六希玛利亚", "metis": "木卫十六墨提斯",
    "mimas": "土卫一弥玛斯", "enceladus": "土卫二恩克拉多斯", "tethys": "土卫三忒提斯",
    "dione": "土卫四狄俄涅", "rhea": "土卫五瑞亚", "titan": "土卫六泰坦",
    "hyperion": "土卫七海伯利安", "iapetus": "土卫八伊阿珀托斯", "phoebe": "土卫九福柏",
    "janus": "土卫十雅努斯",
    "ariel": "天卫一艾瑞尔", "umbriel": "天卫二乌姆布里尔", "titania": "天卫三泰坦妮亚",
    "oberon": "天卫四奥伯龙", "miranda": "天卫五米兰达", "puck": "天卫十五帕克",
    "triton": "海卫一特里同", "nereid": "海卫二涅瑞伊得", "proteus": "海卫八普罗透斯",
    "charon": "冥卫一卡戎", "nix": "冥卫二尼克斯", "hydra": "冥卫三许德拉",
    "moon": "月球",
}
MOON_OLD_SLUG = {
    "火卫一": "phobos", "土卫二": "enceladus", "木卫二": "europa", "月球": "moon",
    "土卫六": "titan", "木卫三": "ganymede", "木卫一": "io", "木卫四": "callisto",
    "土卫五": "rhea", "天卫三": "titania", "海卫一": "triton", "冥卫一": "charon",
}
# 复用卡（旧中文名 → 星野笔记 slug），用于补齐英文名/质量
REUSE_ASTRO = {
    "水星": "mercury", "火星": "mars", "金星": "venus", "地球": "earth", "土星": "saturn", "木星": "jupiter",
    "谷神星": "ceres", "冥王星": "pluto", "阋神星": "eris", "鸟神星": "makemake",
    "海王星": "neptune", "天王星": "uranus",
    "比邻星": "proxima_centauri", "巴纳德星": "barnard_s_star", "特拉比斯特 1": "trappist_1",
    "格利泽581": "gliese_581", "开普勒186": "kepler_186",
    "太阳": "sun", "南门二A": "alphacen_a", "鲸鱼座 τ": "tau_ceti", "开普勒22": "kepler_22",
    "开普勒452": "kepler_452", "巨蟹座55": "cancri_55",
    "大角星": "arcturus", "毕宿五": "aldebaran", "娄宿三": "hamal", "奎宿九": "mirach",
    "蒭藁增二": "mira", "北河三": "pollux",
    "参宿一": "alnitak", "参宿二": "alnilam", "参宿三": "mintaka", "参宿七": "rigel",
    "天津四": "deneb", "弧矢二": "aludra", "弧矢增二十二": "naos",
    "参宿四": "betelgeuse", "心宿二": "antares", "盾牌座UY": "uy_scuti",
    "史蒂文森2-18": "stephenson_2_18", "仙王座 RW": "rw_cephei", "英仙座 S": "s_persei",
    "V404 天鹅座": "v404_cyg", "天鹅座 X-1": "cyg_x1", "人马座A*": "sgr_a_star",
    "M87*": "m87_star", "TON 618": "ton618", "凤凰座A": "phoenix_a",
    "环状星云": "m57", "马头星云": "horsehead", "蟹状星云": "m1", "猎户座大星云": "m42",
    "鹰状星云": "m16", "蜘蛛星云": "tarantula", "猫眼星云": "ngc6543", "三叶星云": "m20",
    "面纱星云": "ngc6960", "礁湖星云": "m8", "玫瑰星云": "rosette", "船底座星云": "ngc3372",
    "草帽星系": "m104", "三角座星系": "m33", "涡状星系": "m51", "银河系": "milky_way",
    "风车星系": "m101", "仙女座星系": "m31", "雪茄星系": "m82", "向日葵星系": "ngc5055",
    "黑眼星系": "m64", "南风车星系": "m83", "NGC 1300": "ngc1300", "波德星系": "m81",
    "本星系群": "local_group", "后发座星系团": "coma_cluster", "室女座星系团": "virgo_cluster",
    "拉尼亚凯亚超星系团": "laniakea", "武仙-北冕座长城": "hercules_corona_wall",
    "可观测宇宙": "observable_universe",
}
# 复用卡中 astro.json 精档未收录者的稳定 slug
REUSE_SLUG = {
    "参宿六": "saiph", "十字架二": "acrux", "天鹅座χ": "chi_cyg", "WOH G64": "woh_g64",
    "卷舌二": "zeta_per", "海山二": "eta_carinae", "金牛座 ε": "ain", "辇道增七": "albireo",
    "仙后座 ρ": "rho_cas", "天蝎座 AH": "ah_sco", "大犬座 VY": "vy_cma", "天鹅座 NML": "nml_cyg",
    "麒麟座V616": "v616_mon", "M31*": "m31_star", "NGC 1275*": "ngc1275_star",
    "半人马座A*": "cen_a_star", "3C 273": "3c_273",
    "室女座超星系团": "virgo_supercluster", "夏普力超星系团": "shapley_supercluster",
    "巨引源": "great_attractor", "英仙-双鱼超星系团": "perseus_pisces_supercluster",
    "斯隆长城": "sloan_great_wall", "南极墙": "south_pole_wall",
}
# 复用卡里 astro.json 没有的星（补 massKg 用 HYG proper）
REUSE_HYG = {
    "参宿六": "Saiph", "天鹅座χ": None, "WOH G64": None,
    "十字架二": "Acrux", "金牛座 ε": None, "辇道增七": "Albireo",
    "卷舌二": None, "海山二": None, "弧矢七": "Adhara", "麒麟座V616": None,
    "M31*": None, "NGC 1275*": None, "半人马座A*": None, "3C 273": None,
    "室女座超星系团": None, "夏普力超星系团": None, "巨引源": None,
    "英仙-双鱼超星系团": None, "斯隆长城": None, "南极墙": None,
}

# 新增 90 颗（category, slug, name, nameEn, astroId|None, hygProper|None, hint, diameterKm|None, massKg|None）
NEW = [
    # --- 天然卫星 20（全部带中文专名，真实 NASA 原图） ---
    ("moon", "deimos", "火卫二得摩斯", "Deimos", "deimos", None, "火星的小卫星，表面盖满细软风化层", None, None),
    ("moon", "amalthea", "木卫五阿玛尔忒亚", "Amalthea", "amalthea", None, "木星内侧暗红色的不规则小卫星", None, None),
    ("moon", "himalia", "木卫六希玛利亚", "Himalia", "himalia", None, "木星最大的不规则卫星", None, None),
    ("moon", "metis", "木卫十六墨提斯", "Metis", "metis", None, "木星最内侧的小卫星，飞快绕行", None, None),
    ("moon", "mimas", "土卫一弥玛斯", "Mimas", "mimas", None, "有一道巨大撞击坑，被叫做「死星」", None, None),
    ("moon", "tethys", "土卫三忒提斯", "Tethys", "tethys", None, "冰质卫星，表面横贯两千公里大峡谷", None, None),
    ("moon", "dione", "土卫四狄俄涅", "Dione", "dione", None, "冰面上布满亮色条纹的土星卫星", None, None),
    ("moon", "hyperion", "土卫七海伯利安", "Hyperion", "hyperion", None, "像多孔海绵一样轻盈的怪形状卫星", None, None),
    ("moon", "iapetus", "土卫八伊阿珀托斯", "Iapetus", "iapetus", None, "一面雪白一面漆黑的「阴阳脸」卫星", None, None),
    ("moon", "phoebe", "土卫九福柏", "Phoebe", "phoebe", None, "逆向绕行的暗色冰岩卫星", None, None),
    ("moon", "janus", "土卫十雅努斯", "Janus", "janus", None, "与土卫十一共用轨道的「共轨双子」", None, None),
    ("moon", "ariel", "天卫一艾瑞尔", "Ariel", "ariel", None, "天王星系统里最明亮的冰峡谷卫星", None, None),
    ("moon", "umbriel", "天卫二乌姆布里尔", "Umbriel", "umbriel", None, "天王星最暗的古老撞击坑卫星", None, None),
    ("moon", "oberon", "天卫四奥伯龙", "Oberon", "oberon", None, "天王星最外侧的大卫星，深色坑底", None, None),
    ("moon", "miranda", "天卫五米兰达", "Miranda", "miranda", None, "布满断崖与巨大峡谷的「碎裂」卫星", None, None),
    ("moon", "puck", "天卫十五帕克", "Puck", "puck", None, "天王星环外的小牧羊犬卫星", None, None),
    ("moon", "nereid", "海卫二涅瑞伊得", "Nereid", "nereid", None, "沿极扁长轨道绕海王星运行", None, None),
    ("moon", "proteus", "海卫八普罗透斯", "Proteus", "proteus", None, "海王星第二大的黑色土豆形卫星", None, None),
    ("moon", "nix", "冥卫二尼克斯", "Nix", "nix", None, "冥王星的双瓣花生形小卫星", None, None),
    ("moon", "hydra", "冥卫三许德拉", "Hydra", "hydra", None, "冥王星最外侧的不规则小卫星", None, None),
    # --- 行星 & 矮行星 1 ---
    ("planet", "haumea", "妊神星", "Haumea", "haumea", None, "自转仅 4 小时的鸡蛋形矮行星", None, None),
    # --- 恒星 41 ---
    ("star", "polaris", "北极星", "Polaris", None, "Polaris", "小熊座尾尖的指路北极星", None, None),
    ("star", "altair", "牛郎星", "Altair", "altair", "Altair", "夏季大三角之一，银河西岸的亮星", None, None),
    ("star", "vega", "织女星", "Vega", "vega", "Vega", "夏季大三角最亮的星，曾作北极星", None, None),
    ("star", "sirius_a", "天狼星A", "Sirius A", "sirius_a", "Sirius", "夜空最亮的恒星，大犬座主星", None, None),
    ("star", "canopus", "老人星", "Canopus", "canopus", "Canopus", "全天第二亮星，南天航海指路明灯", None, None),
    ("star", "dubhe", "天枢", "Dubhe", None, "Dubhe", "北斗七星勺口外侧的指极星", None, None),
    ("star", "merak", "天璇", "Merak", None, "Merak", "北斗七星勺口内侧，连线指向北极星", None, None),
    ("star", "phecda", "天玑", "Phecda", None, "Phecda", "北斗七星勺底第三星", None, None),
    ("star", "megrez", "天权", "Megrez", None, "Megrez", "北斗七星斗柄与斗身相接处", None, None),
    ("star", "alioth", "玉衡", "Alioth", None, "Alioth", "北斗七星中最明亮的一颗", None, None),
    ("star", "mizar", "开阳", "Mizar", None, "Mizar", "北斗斗柄第二星，肉眼可见伴星辅", None, None),
    ("star", "alkaid", "摇光", "Alkaid", None, "Alkaid", "北斗七星斗柄末端的蓝白亮星", None, None),
    ("star", "procyon_a", "南河三", "Procyon A", None, "Procyon", "冬季大三角之一，小犬座主星", None, None),
    ("star", "formalhaut", "北落师门", "Fomalhaut", "formalhaut", "Fomalhaut", "南鱼座 lone 亮星，周围有尘埃环", None, None),
    ("star", "regulus", "轩辕十四", "Regulus", "regulus", "Regulus", "狮子座心脏位置的蓝白亮星", None, None),
    ("star", "spica", "角宿一", "Spica", "spica", "Spica", "室女座最亮的蓝白双星", None, None),
    ("star", "algol", "大陵五", "Algol", "algol", "Algol", "著名的「魔星」，周期性变暗的食双星", None, None),
    ("star", "pegasi_51", "飞马座51", "51 Pegasi", "pegasi_51", None, "发现首颗类太阳系外行星的恒星", None, None),
    ("star", "eridani_40a", "波江座40A", "40 Eridani A", "eridani_40a", None, "离太阳很近的橙矮星三合星主星", None, None),
    ("star", "beta_pictoris", "绘架座β", "Beta Pictoris", "beta_pictoris", None, "带着巨大尘埃盘与系外行星的年轻恒星", None, None),
    ("star", "capella", "五车二", "Capella", "capella_aa", "Capella", "御夫座最亮星，实为两对双星", None, None),
    ("star", "mirfak", "天船三", "Mirfak", "mirfak", "Mirfak", "英仙座最亮的黄白超巨星", None, None),
    ("star", "wezen", "弧矢一", "Wezen", "wezen", "Wezen", "大犬座金黄色的亮超巨星", None, None),
    ("star", "almaaz", "御夫座ε", "Epsilon Aurigae", "almaaz", None, "被厚重尘埃盘周期性遮暗的食变星", None, None),
    ("star", "diphda", "土司空", "Diphda", None, "Diphda", "鲸鱼座最亮的橙红巨星", None, None),
    ("star", "bellatrix", "参宿五", "Bellatrix", None, "Bellatrix", "猎户座左肩的蓝白亮星", None, None),
    ("star", "adhara", "弧矢七", "Adhara", "adhara", "Adhara", "大犬座明亮的蓝白亮巨星", None, None),
    ("star", "achernar", "水委一", "Achernar", None, "Achernar", "波江座最亮星，自转极快呈扁球形", None, None),
    ("star", "hadar", "马腹一", "Hadar", None, "Hadar", "半人马座亮蓝巨星，南十字邻居", None, None),
    ("star", "mimosa", "十字架三", "Mimosa", None, "Mimosa", "南十字座最亮的蓝白巨星", None, None),
    ("star", "castor", "北河二", "Castor", "castor_a1", "Castor", "双子座里的六合星系统", None, None),
    ("star", "alpheratz", "壁宿二", "Alpheratz", "alpheratz", "Alpheratz", "仙女座与飞马座交界的亮星", None, None),
    ("star", "pistol_star", "手枪星", "Pistol Star", "pistol_star", None, "银河系中心附近的高光度蓝变星", None, None),
    ("star", "r136a1", "R136a1", "R136a1", "r136a1", None, "已知质量最大的恒星之一", None, None),
    ("star", "mu_cephei", "造父四", "Mu Cephei", "mu_cephei", None, "深红如石榴的「石榴星」特超巨星", None, None),
    ("star", "sirius_b", "天狼星B", "Sirius B", "sirius_b", None, "地球大小的白矮星，伴着天狼星A", None, None),
    ("star", "eridani_40b", "波江座40B", "40 Eridani B", "eridani_40b", None, "人类最早确认的白矮星", None, None),
    ("star", "procyon_b", "南河三B", "Procyon B", "procyon_b", None, "南河三system里的致密白矮星伴星", None, None),
    ("star", "crab_pulsar", "蟹云脉冲星", "Crab Pulsar", "crab_pulsar", None, "蟹状星云中心每秒转 30 圈的中子星", None, None),
    ("star", "vela_pulsar", "船帆脉冲星", "Vela Pulsar", "vela_pulsar", None, "船帆座超新星遗迹里的明亮脉冲星", 20, None),
    ("star", "sgr_1806_20", "SGR 1806-20", "SGR 1806-20", "sgr_1806_20", None, "曾照亮半个银河系的超级磁星", None, None),
    # --- 黑洞 4 ---
    ("black_hole", "gaia_bh1", "盖亚BH1", "Gaia BH1", "gaia_bh1", None, "距地球最近的黑洞，约 1560 光年", None, None),
    ("black_hole", "ic1101_bh", "IC 1101 中心黑洞", "IC 1101 black hole", "ic1101_bh", None, "巨型星系 IC 1101 核心的超大黑洞", None, None),
    ("black_hole", "oj_287", "OJ 287", "OJ 287", "oj_287", None, "约 12 年周期爆发的双黑洞系统", None, None),
    ("black_hole", "j2157-3602", "J2157-3602", "J2157-3602", "j2157-3602", None, "已知增长最快的超大质量黑洞", None, None),
    # --- 星云 10 ---
    ("nebula", "ngc7293", "螺旋星云", "Helix Nebula (NGC 7293)", "ngc7293", None, "被称为「上帝之眼」的行星状星云", None, None),
    ("nebula", "m2_9", "蝴蝶星云", "M2-9 (Twin Jet Nebula)", "m2_9", None, "双极喷流展开成蝴蝶翅膀的星云", None, None),
    ("nebula", "m27", "哑铃星云", "Dumbbell Nebula", "m27", None, "人类发现的第一个行星状星云", None, None),
    ("nebula", "m17", "天鹅星云", "Omega Nebula", "m17", None, "人马座形似天鹅与 Ω 的发射星云", None, None),
    ("nebula", "ngc7000", "北美洲星云", "North America Nebula", "ngc7000", None, "轮廓酷似北美洲大陆的发光星云", None, None),
    ("nebula", "barnards_loop", "巴纳德环", "Barnard's Loop", "barnards_loop", None, "横跨猎户座的巨大发光弧", None, None),
    ("nebula", "ngc7635", "气泡星云", "Bubble Nebula (NGC 7635)", None, None, "恒星风吹出的巨大发光气泡", 7*LY, None),
    ("nebula", "ic1805", "心脏星云", "Heart Nebula (IC 1805)", None, None, "形似一颗跳动心脏的发射星云", 150*LY, None),
    ("nebula", "ic1848", "灵魂星云", "Soul Nebula (IC 1848)", None, None, "与心脏星云相邻的仙后座星云", 100*LY, None),
    ("nebula", "ngc2024", "火焰星云", "Flame Nebula (NGC 2024)", None, None, "猎户座腰带下如火焰升腾的星云", 5*LY, None),
    # --- 星系 10 ---
    ("galaxy", "m87", "室女座A", "Messier 87", "m87", None, "拍下首张黑洞照片的巨型椭圆星系", None, None),
    ("galaxy", "ic1101", "IC 1101", "IC 1101", "ic1101", None, "已知体积最大的星系之一", None, None),
    ("galaxy", "stephens_quintet", "斯蒂芬五重星系", "Stephan's Quintet", "stephens_quintet", None, "韦布首批深空照里的五星系共舞", None, None),
    ("galaxy", "ngc4038", "天线星系", "Antennae Galaxies", "ngc4038", None, "两星系碰撞甩出长长触须", None, None),
    ("galaxy", "ngc4565", "针状星系", "Needle Galaxy (NGC 4565)", "ngc4565", None, "侧对地球的细长旋涡星系", None, None),
    ("galaxy", "ngc5128", "半人马 A", "Centaurus A", "ngc5128", None, "被暗尘带横切的并合星系", None, None),
    ("galaxy", "ngc0253", "银币星系", "Silver Coin Galaxy (NGC 253)", "ngc0253", None, "玉夫座明亮的星暴棒旋星系", None, None),
    ("galaxy", "ngc6946", "烟花星系", "Fireworks Galaxy (NGC 6946)", "ngc6946", None, "超新星频发像不停放烟花", None, None),
    ("galaxy", "ngc3115", "纺锤星系", "Spindle Galaxy (NGC 3115)", "ngc3115", None, "经典的透镜状「纺锤」星系", None, None),
    ("galaxy", "ngc4438", "眼睛星系", "Eyes Galaxy (NGC 4438)", "ngc4438", None, "正在相互作用的一对星系", None, None),
    # --- 大尺度结构 4 ---
    ("structure", "cfa2_wall", "CfA2 长城", "CfA2 Great Wall", None, None, "人类发现的第一条星系「宇宙长城」", 400000000 * 9.461e12, None),
    ("structure", "abell_0426", "英仙座星系团", "Abell 426 (Perseus Cluster)", "abell_0426", None, "最亮的 X 射线星系团之一", 101317373892151136, None),
    ("structure", "bootes_void", "牧夫座空洞", "Boötes Void", None, None, "直径约 3.3 亿光年的巨大宇宙空洞", 330000000 * 9.461e12, None),
    ("structure", "cosmic_web", "宇宙网", "Cosmic Web", None, None, "由星系纤维与空洞织成的宇宙大网", 93000000000 * 9.461e12, None),
]


def sup(n: int) -> str:
    return str(n).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"))


def fmt_kg(m) -> str:
    if m is None:
        return ""
    try:
        m = float(m)
    except (TypeError, ValueError):
        return ""
    if not math.isfinite(m) or m <= 0 or m > 1e55:
        return ""  # 异常单位（如星系团 1e66 kg）一律不采信
    exp = int(math.floor(math.log10(m)))
    mant = m / (10 ** exp)
    s = f"{mant:.2f}".rstrip("0").rstrip(".")
    return f"约 {s}×10{sup(exp)} kg"


def fmt_diam(km) -> str:
    if km is None:
        return ""
    km = float(km)
    if km <= 0:
        return ""
    if km < 1e5:
        return f"约 {round(km):,} km"
    if km < 1e8:
        v = km / 1e4
        s = f"{v:,.0f}" if v >= 1000 else f"{v:.1f}"
        return f"约 {s} 万 km"
    ly = km / 9.4607e12
    if ly < 1:
        return f"约 {km / 1e8:,.0f} 亿 km"
    if ly < 1e4:
        return f"约 {ly:,.0f} 光年"
    return f"约 {ly / 1e4:,.2f} 万光年"


def mass_from_astro(aid):
    x = ASTRO_OBJS.get(aid)
    if not x:
        return None
    return (x.get("physical") or {}).get("mass_kg")


def mass_from_hyg(proper):
    x = HYG.get(proper)
    if not x:
        return None
    return ((x.get("estimate") or {}).get("mass_sun") or {}).get("mass_kg")


def radius_from_hyg(proper):
    x = HYG.get(proper)
    if not x:
        return None
    return ((x.get("estimate") or {}).get("radius_sun") or {}).get("radius_km")


RETIRED = {
    "蒂加登星", "沃尔夫359", "罗斯128", "鲁坦星", "罗斯154", "格利泽699", "卡普坦星", "拉卡伊9352",
    "开普勒37", "开普勒62", "开普勒10", "开普勒20", "开普勒11",
    "英仙座 ζ", "大犬座 ο²", "天鹅座 ω²", "人马座 η", "武仙座 α",
    "大麦哲伦云X-1",
}


def build():
    rows = []
    seen = set()

    # 1) 复用 113 张
    for old_name, c in OLD.items():
        if old_name in RETIRED:
            continue
        raw = c["hero"]
        if raw == "cluster":
            continue  # 星团 12 张退役
        cat = "star" if raw in ("red_dwarf", "yellow_dwarf", "blue_supergiant", "red_giant", "red_supergiant") else raw
        if cat not in CATS:
            continue
        if cat == "moon":
            slug = MOON_OLD_SLUG[old_name]
            name = MOON_NAME[slug]
            aid = slug
        else:
            slug = REUSE_ASTRO.get(old_name) or None
            name = old_name
            aid = slug
        cid = f"{cat}:{aid or REUSE_SLUG[old_name]}"
        assert cid not in seen, cid
        seen.add(cid)
        ao = ASTRO_OBJS.get(aid) if aid else None
        name_en = (ao or {}).get("name_en") or c.get("nameEn") or name
        if name_en and name_en.isupper():
            name_en = name_en.title()
        mass = mass_from_astro(aid) if aid else None
        if mass is None and old_name in REUSE_HYG:
            mass = mass_from_hyg(REUSE_HYG[old_name])
        dkm = c.get("diameterKm")
        if dkm is None and ao:
            r = (ao.get("physical") or {}).get("radius_km")
            if r:
                dkm = 2 * r
        dtext = c.get("diameterText") or fmt_diam(dkm)
        rows.append({
            "id": cid, "category": cat, "rarity": CATS[cat][1],
            "name": name, "nameEn": name_en,
            "subtype": (ao or {}).get("subtype") or CATS[cat][0],
            "diameterKm": "" if dkm is None else round(float(dkm), 2),
            "diameterText": dtext,
            "massKg": "" if mass is None else mass,
            "massText": fmt_kg(mass),
            "hint": c.get("hint") or (ao or {}).get("tagline") or "",
            "big": c["big"], "thumb": c["url"],
            "astroId": aid or "", "astroUrl": f"{SITE}/objects/{aid}/" if aid else "",
            "imgPlan": "reuse",
        })

    # 2) 新增 90 张
    for cat, slug, name, name_en, aid, hyg, hint, dkm_ov, mkg_ov in NEW:
        cid = f"{cat}:{slug}"
        assert cid not in seen, cid
        seen.add(cid)
        ao = ASTRO_OBJS.get(aid) if aid else None
        ph = (ao or {}).get("physical") or {}
        dkm = dkm_ov
        if dkm is None and ph.get("radius_km"):
            dkm = 2 * ph["radius_km"]
        if dkm is None and hyg:
            r = radius_from_hyg(hyg)
            if r:
                dkm = 2 * r
        mass = mkg_ov if mkg_ov is not None else mass_from_astro(aid)
        if mass is None and hyg:
            mass = mass_from_hyg(hyg)
        big = f"atlas/cards/{cat}__{slug}.webp"
        thumb = f"atlas/cards/thumbs/{cat}__{slug}.webp"
        rows.append({
            "id": cid, "category": cat, "rarity": CATS[cat][1],
            "name": name, "nameEn": name_en,
            "subtype": (ao or {}).get("subtype") or CATS[cat][0],
            "diameterKm": "" if dkm is None else round(float(dkm), 2),
            "diameterText": fmt_diam(dkm),
            "massKg": "" if mass is None else mass,
            "massText": fmt_kg(mass),
            "hint": hint,
            "big": big, "thumb": thumb,
            "astroId": aid or "", "astroUrl": f"{SITE}/objects/{aid}/" if aid else "",
            "imgPlan": "new",
        })

    # 断言精确口径
    assert len(rows) == 203, len(rows)
    assert sum(r["imgPlan"] == "reuse" for r in rows) == 113
    assert sum(r["imgPlan"] == "new" for r in rows) == 90
    from collections import Counter
    cnt = Counter(r["category"] for r in rows)
    assert cnt == {"moon": 32, "planet": 13, "star": 83, "black_hole": 15,
                   "nebula": 22, "galaxy": 22, "structure": 16}, cnt
    assert all("1e" not in r["massText"] and "kg" in r["massText"] for r in rows if r["massText"])

    cols = ["id", "category", "rarity", "name", "nameEn", "subtype",
            "diameterKm", "diameterText", "massKg", "massText", "hint",
            "big", "thumb", "astroId", "astroUrl", "imgPlan"]
    out = ROOT / "scripts/atlas-roster.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print("wrote", out, len(rows), "rows", dict(cnt))
    print("mass coverage:", sum(bool(r["massText"]) for r in rows), "/", len(rows))
    print("diameter coverage:", sum(bool(r["diameterText"]) for r in rows), "/", len(rows))
    return rows


if __name__ == "__main__":
    build()
