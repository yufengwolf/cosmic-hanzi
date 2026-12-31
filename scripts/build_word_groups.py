"""为每个认读汉字生成组词：天体/天文词汇优先，尽量一字双天文词。

输出 word-groups.js：
  var WORD_GROUPS = { "比": ["比邻星", "比较"], ... };
  var ASTRO_GROUP_CHARS = "比银星...";   // 含天文组词的字，UI 打「天文」标

数据源：
  - word-bank.js（all 全部 2536 字）
  - scripts/cosmic-roster.csv（72 天体名）
  - jieba dict.txt（高频现代汉语词频表，仅做兜底）
"""
from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from pathlib import Path

import jieba

ROOT = Path(__file__).resolve().parent.parent
JIEBA_DICT = Path(jieba.__file__).parent / "dict.txt"

# 生硬专名/地名人名的过滤表（避免「田伯光」「马朝旭」「米格」之类出现在儿童识字卡上）
BAD_WORDS = {
    "光绪", "乾隆", "康熙", "雍正", "皇帝", "战争", "死亡", "自杀", "毒品",
    "山东", "山西", "上海", "深圳", "巴黎", "巴西", "印度", "越南", "缅甸",
    "田伯光", "马朝旭", "米格", "田福堂", "丁能通", "米兰", "牛顿", "爱因斯坦", "哥白尼", "伽利略",
    "孙少平", "孙少安", "少安", "少平", "润叶", "晓霞", "北京", "上海", "广州", "天津",
    "广东", "广西", "河北", "河南", "湖南", "湖北", "江西", "江苏", "浙江", "安徽",
    "福建", "四川", "云南", "贵州", "陕西", "山西", "辽宁", "吉林", "黑龙江",
    "毛泽东", "邓小平", "江泽民", "胡锦涛", "习近平", "孙中山", "周恩来", "朱德",
    "刘少奇", "华国锋", "蒋介石", "宋美龄", "张学良", "李自成", "成吉思汗",
    "总统", "部长", "将军", "司令", "政协", "人大", "国务院", "党委",
    "股东", "干部", "丈夫", "妻子", "老板", "经理", "领导", "客户", "员工",
    "光绪帝", "秦始皇", "汉武帝", "诸葛亮", "司马光",
}
DIGITS = set("一二三四五六七八九十两")

# 儿童友好高频词加权（用于第二个词或天文词不足时兜底）
KID_BOOST = {
    "天空", "阳光", "光明", "明亮", "开心", "快乐", "朋友", "家人", "大家",
    "小狗", "小猫", "小鸟", "花朵", "大树", "高山", "大海", "小河", "火车",
    "汽车", "飞机", "轮船", "星星", "月亮", "太阳", "白天", "黑夜", "今天",
    "明天", "昨天", "时间", "时候", "人们", "一个", "二月", "三月", "四月",
    "五月", "六月", "七月", "八月", "九月", "十月", "比较", "比如", "银行",
    "星期", "月份", "黑暗", "地方", "自己", "我们", "他们", "什么", "为什么",
    "万年", "千万", "千米", "人民", "东方", "大米", "花草", "树木", "毛巾",
    "入口", "出口", "工厂", "工人", "农民", "士兵", "里面", "外面", "前面",
    "后面", "左右", "上下", "多少", "大小", "冷热", "明暗", "早晚", "四季",
    "天气", "空气", "水分", "石头", "沙子", "泥土", "河水", "海水", "湖水",
    "开心", "玩耍", "学习", "读书", "写字", "画画", "唱歌", "跳舞", "跑步",
}

# 精选天文词汇：越靠前越贴近儿童认知；实际排序还会综合「本字打头 / 词长」
ASTRO_TIER1 = [
    "太阳", "月亮", "月球", "地球", "星星", "星空", "银河", "宇宙",
    "火星", "水星", "金星", "木星", "土星", "天王星", "海王星", "冥王星",
    "恒星", "行星", "卫星", "彗星", "流星", "陨石", "星云", "星系", "星团",
    "星座", "黑洞", "白矮星", "中子星", "超新星", "北极星", "天狼星",
    "织女星", "牛郎星", "大角星", "比邻星", "太阳系", "银河系",
    "日光", "月光", "星光", "日食", "月食", "极光", "光年", "天文",
    "望远镜", "火箭", "飞船", "太空", "航天", "宇航员", "空间站",
    "轨道", "引力", "公转", "自转", "潮汐", "星轨", "星海", "星河",
    "星辉", "星图", "星尘", "天球", "赤道", "黄道", "探测器", "陨星",
    "星野", "天体", "光环", "小行星", "矮行星", "行星环", "土星环",
]

ASTRO_TIER2 = [
    "红巨星", "黄矮星", "红矮星", "脉冲星", "类星体", "变星", "双星", "亮星",
    "星系团", "球状星团", "疏散星团", "发射星云", "反射星云", "暗星云",
    "行星状星云", "螺旋星系", "椭圆星系", "不规则星系", "棒旋星系",
    "吸积盘", "事件视界", "引力波", "暗物质", "暗能量", "大爆炸",
    "微波背景", "光谱", "红移", "视差", "光速", "磁场", "日冕", "日珥",
    "黑子", "光球", "色球", "太阳风", "太阳耀斑", "太阳黑子", "月相",
    "月海", "月壤", "月面", "月壳", "月核", "月球背面", "环形山",
    "陨石坑", "潮汐锁定", "逃逸速度", "星体", "星核", "星表", "星等",
    "星象", "星盘", "巡天", "观测", "赤经", "赤纬", "黄道面", "白道",
    "本影", "半影", "全食", "环食", "偏食", "彗尾", "彗核", "彗发",
    "小行星带", "柯伊伯带", "奥尔特云", "类地行星", "气态巨行星", "冰巨星",
    "系外行星", "宜居带", "超新星遗迹", "蟹状星云", "猎户座大星云",
    "仙女座星系", "涡状星系", "风车星系", "雪茄星系", "向日葵星系", "本星系群",
    "室女座星系团", "拉尼亚凯亚", "巨引源", "宇宙网", "可观测宇宙",
    "视界", "奇点", "白洞", "虫洞", "引力透镜", "相对论", "太空舱",
    "登月舱", "月球车", "火星车", "人造卫星", "宇宙飞船", "航天飞机",
    "运载火箭", "发射场", "测控站", "深空探测", "月背", "星港", "星舰",
    "星云团", "星协", "星系晕", "星系核", "星系盘", "星系臂", "旋臂",
    "暗星", "蓝巨星", "黄超巨星", "红超巨星", "白矮", "褐矮星", "原恒星",
    "主序星", "伴星", "母星", "中子", "质子", "氦核", "核聚变", "核反应",
]

# 88 星座里孩子最常听到的
CONSTELLATIONS = [
    "白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座", "天秤座",
    "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座", "仙后座", "仙王座",
    "大熊座", "小熊座", "天鹅座", "天琴座", "天鹰座", "猎户座", "御夫座",
    "牧夫座", "长蛇座", "半人马座", "南十字座", "飞马座", "仙女座",
    "英仙座", "武仙座", "天龙座", "海豚座", "巨蛇座", "乌鸦座", "后发座",
    "波江座", "鲸鱼座", "麒麟座", "小犬座", "大犬座", "北冕座", "南冕座",
    "豺狼座", "天坛座", "杜鹃座", "孔雀座", "天鹤座", "凤凰座", "剑鱼座",
]

# 常见字优先搭配的儿童友好词（避免「米→米粉」「人→半人马座」这类生硬组合）
PREFER_COMMON = {
    "一": ["一个"], "二": ["二月"], "三": ["三月"], "人": ["人们"], "大": ["大家"],
    "小": ["小鸟"], "山": ["高山"], "水": ["小河"], "火": ["火车"], "月": ["月亮"],
    "日": ["日出"], "天": ["天空"], "地": ["大地"], "风": ["大风"], "云": ["白云"],
    "米": ["玉米"], "田": ["田地"], "马": ["小马"], "门": ["大门"], "土": ["泥土"],
    "木": ["树木"], "金": ["金色"], "海": ["大海"], "白": ["白天"], "黑": ["黑夜"],
    "东": ["东西"], "西": ["西边"], "南": ["南方"], "北": ["北方"], "中": ["中国"],
    "上": ["上面"], "下": ["下面"], "星": ["星星"], "光": ["光明"], "太": ["太阳"],
    "阳": ["阳光"], "生": ["生日"], "明": ["明天"], "今": ["今天"], "家": ["家人"],
    "花": ["花朵"], "鸟": ["小鸟"], "鱼": ["小鱼"], "虫": ["虫子"], "雨": ["雨水"],
}
# 词典未覆盖的少量字手工补词
MANUAL = {
    "捡": "捡起", "刨": "刨土", "蹦": "蹦跳", "秤": "天秤", "扛": "扛住",
    "唉": "唉声", "馋": "馋嘴", "叼": "叼着", "拣": "拣选", "皆": "皆是",
    "糠": "米糠", "拴": "拴住",
}


def load_chars() -> list[str]:
    s = (ROOT / "word-bank.js").read_text(encoding="utf8")
    m = re.search(r"\ball\s*:\s*(\[[\s\S]*?\])\s*,\s*phases", s)
    if not m:
        raise RuntimeError("word-bank.js 缺少 all 字库")
    arr = json.loads(m.group(1))
    return [w["c"] if isinstance(w, dict) else w for w in arr]


def load_cosmic_names() -> list[str]:
    with (ROOT / "scripts/cosmic-roster.csv").open(encoding="utf-8-sig", newline="") as f:
        return [row["天体名称"].strip() for row in csv.DictReader(f) if row.get("天体名称")]


def load_jieba() -> dict[str, list[tuple[int, str]]]:
    """按字索引高频词：(freq, word)，只含纯汉字 2-3 字词。"""
    idx = defaultdict(list)
    with JIEBA_DICT.open(encoding="utf8") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 3:
                continue
            w, freq = parts[0], int(parts[1])
            if not (2 <= len(w) <= 3) or not all("\u4e00" <= ch <= "\u9fff" for ch in w):
                continue
            if freq < 120 or w in BAD_WORDS:
                continue
            for ch in set(w):
                idx[ch].append((freq, w))
    for ch in idx:
        idx[ch].sort(key=lambda x: (0 if x[1] in KID_BOOST else 1, -x[0], len(x[1]), x[1]))
    return idx


def main():
    chars = load_chars()
    char_set = set(chars)
    jb = load_jieba()
    astro_words = ASTRO_TIER1 + load_cosmic_names() + CONSTELLATIONS + ASTRO_TIER2
    # 只保留纯汉字、且至少含一个字库汉字的天文词；去重保序
    seen_w = set()
    ordered_astro = []
    for w in astro_words:
        if w in seen_w or not (2 <= len(w) <= 6) or not all("\u4e00" <= c <= "\u9fff" for c in w):
            continue
        if not any(c in char_set for c in w):
            continue
        seen_w.add(w)
        ordered_astro.append(w)

    astro_rank = {w: i for i, w in enumerate(ordered_astro)}
    astro_by_char = defaultdict(list)
    for w in ordered_astro:
        for c in set(w):
            if c in char_set:
                astro_by_char[c].append(w)

    groups: dict[str, list[str]] = {}
    astro_chars: list[str] = []
    empty = []
    for c in chars:
        cand = jb.get(c, [])
        common_kid = [w for _, w in cand if c in w and w in KID_BOOST]
        common_hi = [w for f, w in cand if c in w and f >= 3000]
        common = [w for _, w in cand if c in w and w not in BAD_WORDS]

        astro = astro_by_char.get(c, []) if c not in DIGITS else []
        astro.sort(key=lambda w: (0 if w.startswith(c) else 1, astro_rank[w], len(w)))
        astro_front = [w for w in astro if w.startswith(c)]
        astro_other = [w for w in astro if not w.startswith(c)]
        pref = [w for w in PREFER_COMMON.get(c, []) if c in w and w not in BAD_WORDS]
        manual = [MANUAL[c]] if c in MANUAL else []

        valid = lambda w: len(w) >= 2 and c in w and w not in BAD_WORDS
        first_pool = astro_front[:1] + astro_other[:1] + pref + common_kid + common_hi + common + manual
        first = next((w for w in first_pool if valid(w)), c)
        words = [first]
        if len(words[0]) > 1:
            if len(astro_front) >= 2 and first == astro_front[0]:
                second = astro_front[1]
            else:
                # 第二词优先儿童友好常用词，避免「半人马座」这类生硬天文专名凑数
                second_pool = pref + common_kid + common_hi + astro_front[:1] + astro_other[:1] + manual
                second = next((w for w in second_pool if valid(w) and w != first), None)
            if second:
                words.append(second)
        groups[c] = words
        if astro:
            astro_chars.append(c)

    js = "/* 自动生成：scripts/build_word_groups.py，天文词汇优先 */\n"
    js += "var WORD_GROUPS = " + json.dumps(groups, ensure_ascii=False, separators=(",", ":")) + ";\n"
    js += "var ASTRO_GROUP_CHARS = " + json.dumps("".join(astro_chars), ensure_ascii=False) + ";\n"
    (ROOT / "word-groups.js").write_text(js, encoding="utf8")
    astro_entries = sum(1 for c in chars for w in groups[c] if w in astro_rank)
    print(f"chars={len(chars)} astro_chars={len(astro_chars)} astro_entries={astro_entries} empty={len(empty)} {''.join(empty[:30])}")
    for k in ("比", "银", "星", "阳", "月", "火", "光", "黑", "天", "地", "一", "人", "东", "田", "马", "米"):
        if k in groups:
            print(" ", k, groups[k], "ASTRO" if k in astro_chars else "")


if __name__ == "__main__":
    main()
