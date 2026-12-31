"""把图鉴中纯英文天体名补为中文名（英文名保留到 nameEn 供卡面详情显示）。

权威来源：
- 国家天文台《天文学名词》亮星词条（scripts/_dict_亮星.json）
- 香港太空馆《亮星中英对照表》900+ 星（scripts/_hk_stars.json）
- 其余编号型天体按中文天文惯例补「中文类型/星官名」，不硬编造专名
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "scripts" / "atlas-roster.csv"
CJ = ROOT / "scripts" / "_dict_亮星.json"
HK = ROOT / "scripts" / "_hk_stars.json"

# 香港表同名歧义项：按本条目的 (星座, 拜耳字母) 精确消歧
BAYER_MAP = {"Alp": "a", "Bet": "b", "Gam": "g", "Del": "d", "Del-1": "d1",
             "Eps": "e", "Zet": "z", "Eta": "h", "The": "q", "Iot": "i",
             "Kap": "k", "Lam": "l", "Mu": "m", "Nu": "n", "Xi": "x",
             "Omi": "o", "Pi": "p", "Rho": "r", "Sig": "s", "Tau": "t",
             "Ups": "u", "Phi": "f", "Chi": "x", "Psi": "y", "Ome": "w"}
CON_MAP = {"Vel": "Vel", "Peg": "Peg", "Dra": "Dra", "Vir": "Vir", "Oph": "Oph",
           "CVn": "CVn", "Tau": "Tau", "Car": "Car", "Pup": "Pup", "Aqr": "Aqr"}

# 手工核定：含编号型天体与少数 IAU 新名，遵循中文天文惯例，不编造专名
MANUAL = {
    # 与已有「南门二A/B」「渐台二」同星异名，用音译避让重名
    "star:rigil_kentaurus": "里吉尔肯塔鲁斯",
    "star:toliman": "托利曼",
    "star:sheliak": "谢利亚克",
    "star:markeb": "天社五",
    "star:woh_g64": "WOH G64 星",
    "star:r136a1": "R136a1 星",
    "star:sgr_1806_20": "SGR 1806-20 磁星",
    "star:prima_hyadum": "毕宿四",
    "star:secunda_hyadum": "毕宿三",
    "star:grumium": "天棓一",
    "star:82_g_eri": "波江座 82 G.",
    "star:felis": "猫星",
    "star:96_g_psc": "双鱼座 96 G.",
    "star:alruba": "阿尔鲁巴",
    "star:p_eridani": "波江座 p",
    "star:268_g_cet": "鲸鱼座 268 G.",
    "star:copernicus": "哥白尼星",
    "star:groombridge_1830": "格鲁姆布里奇 1830",
    "black_hole:m87_star": "M87* 黑洞",
    "black_hole:ton618": "TON 618 黑洞",
    "black_hole:m31_star": "M31* 黑洞",
    "black_hole:ngc1275_star": "NGC 1275* 黑洞",
    "black_hole:3c_273": "3C 273 类星体",
    "black_hole:oj_287": "OJ 287 双黑洞",
    "black_hole:j2157-3602": "J2157-3602 黑洞",
    "galaxy:ngc1300": "NGC 1300 棒旋星系",
    "galaxy:ic1101": "IC 1101 椭圆星系",
    "planet:k2_18_b": "K2-18 b 系外行星",
    "planet:lhs_1140_b": "LHS 1140 b 系外行星",
    "planet:wasp_12_b": "WASP-12 b 系外行星",
    "planet:hd_189733_b": "HD 189733 b 系外行星",
    "planet:wasp_107_b": "WASP-107 b 系外行星",
    "planet:trappist_1_b": "TRAPPIST-1 b 系外行星",
    "planet:trappist_1_c": "TRAPPIST-1 c 系外行星",
    "planet:trappist_1_d": "TRAPPIST-1 d 系外行星",
    "planet:trappist_1_e": "TRAPPIST-1 e 系外行星",
    "planet:trappist_1_f": "TRAPPIST-1 f 系外行星",
    "planet:trappist_1_g": "TRAPPIST-1 g 系外行星",
    "planet:trappist_1_h": "TRAPPIST-1 h 系外行星",
}


def load_cj():
    mp = {}
    for it in json.loads(CJ.read_text(encoding="utf-8")):
        zhs = [x.strip().split("，")[0].strip() for x in it["zh"].split(";") if x.strip()]
        for en in it["en"].split(";"):
            key = en.strip().lower()
            if key and zhs and key not in mp:
                mp[key] = zhs[0]
    return mp


def load_hk():
    mp = {}
    for en, zh, bayer, con in json.loads(HK.read_text(encoding="utf-8")):
        zh = zh.split("，")[0].strip()
        mp.setdefault(en.strip().lower(), []).append((zh, bayer, con))
    return mp


def main():
    apply = "--apply" in sys.argv
    with CSV.open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        rows = list(rd)
        fields = rd.fieldnames
    cj = load_cj()
    hk = load_hk()
    bright = json.loads((ROOT.parent / "WorkBuddy_workspace" / "mkdocs-blog" / "docs" / "data" / "catalog-bright.json").read_text(encoding="utf-8"))
    by_proper = {s.get("proper", "").lower(): s for s in bright["stars"] if s.get("proper")}

    existing = {r["name"] for r in rows if re.search(r"[\u4e00-\u9fff]", r["name"])}
    changed, conflicts, unmatched = [], [], []
    for r in rows:
        if re.search(r"[\u4e00-\u9fff]", r["name"]):
            continue
        en = (r.get("nameEn") or r["name"]).strip()
        key = en.lower()
        zh = None
        if r["id"] in MANUAL:
            zh = MANUAL[r["id"]]
        elif key in cj:
            zh = cj[key].split("，")[0].strip()
        elif key in hk:
            cands = hk[key]
            if len(cands) == 1:
                zh = cands[0][0]
            else:
                s = by_proper.get(key, {})
                bayer = BAYER_MAP.get(s.get("bayer", ""), "")
                con = s.get("con", "")
                hit = [c[0] for c in cands if c[2] == con and (not bayer or c[1].startswith(bayer))]
                if len(set(hit)) == 1:
                    zh = hit[0]
                else:
                    unmatched.append((r["id"], en, cands))
        if not zh:
            continue
        if zh in existing and zh != r["name"]:
            conflicts.append((r["id"], en, zh))
        else:
            changed.append((r["id"], en, zh, r["name"]))

    print(f"待改名 {len(changed)} | 冲突 {len(conflicts)} | 无法消歧 {len(unmatched)}")
    for c in conflicts[:30]:
        print("CONFLICT", c)
    for u in unmatched[:20]:
        print("AMBIG", u[0], u[1], u[2])
    if apply and not conflicts and not unmatched:
        m = {cid: zh for cid, _, zh, _ in changed}
        for r in rows:
            if r["id"] in m:
                if not r.get("nameEn"):
                    r["nameEn"] = r["name"]
                r["name"] = m[r["id"]]
        with CSV.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        left = [r["name"] for r in rows if not re.search(r"[\u4e00-\u9fff]", r["name"])]
        print("APPLIED", len(m), "remaining non-zh:", len(left), left[:10])


if __name__ == "__main__":
    main()
