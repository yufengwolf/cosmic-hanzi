"""用已有小行星 AI 图池重混当前 24 张小行星卡图。

不调 API：只从 atlas/raw-ai/asteroid__*.webp 中挑「正常、不雷同」的图，
按视觉特征做最大差异分配，替换 big/thumb。候选与黑名单固化，结果可复现。
"""
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render_ai_cards as r
from compose_atlas_cards import is_clean_frame

RAW = ROOT / "atlas/raw-ai"
CSV = ROOT / "scripts/atlas-roster.csv"

# 新 5 维提示词批次里「离谱」的形态/背景/材质（双瓣雪人、双星、带环、行星弧、镜面晶体）
BAD_NEW_FORM = {2, 6, 7}
BAD_NEW_BG = {2}
BAD_NEW_MAT = {2}
# 目视剔除：地表局部、类地/类火星行星盘、月球特写、带明显行星同框等
BAD_NEW_IDS = {
    "asteroid__1006_lagrangea", "asteroid__1027_aesculapia", "asteroid__1088_mitaka",
    "asteroid__1181_lilith", "asteroid__155_scylla", "asteroid__157_dejanira",
    "asteroid__1871_astyanax", "asteroid__1881_shao", "asteroid__1999_hirayama",
    "asteroid__2000_herschel", "asteroid__2209_tianjin", "asteroid__2263_shaanxi",
    "asteroid__2387_xi_an", "asteroid__2425_shenzhen", "asteroid__253_mathilde",
    "asteroid__2617_jiangxi", "asteroid__280_philia", "asteroid__299_thora",
    "asteroid__3024_hainan", "asteroid__3089_oujianquan", "asteroid__3171_wangshouguan",
    "asteroid__341_california", "asteroid__3425_hurukawa", "asteroid__3560_chenqian",
    "asteroid__3570_wuyeesun", "asteroid__3812_lidaksum", "asteroid__4041_miyamotoyohko",
    "asteroid__434_hungaria", "asteroid__4730_xingmingzhou", "asteroid__4959_niinoama",
}
# 旧批次里目视发现的异常（带地面/大行星弧/画框/小卫星/晶体/带环）
BAD_OLD_IDS = {
    "asteroid__1221_amor", "asteroid__148780_altjira", "asteroid__1862_apollo",
    "asteroid__2103_laverna", "asteroid__2223_sarpedon", "asteroid__238_hypatia",
    "asteroid__239_adrastea", "asteroid__309_fraternitas", "asteroid__32_pomona",
    "asteroid__3431_nakano", "asteroid__4179_toutatis", "asteroid__430_hybris",
    "asteroid__84_klio", "asteroid__944_hidalgo",
    "asteroid__64_angelina", "asteroid__77_frigga", "asteroid__99_dike",
}
# 知名天体直接指定最贴合的真实感图（不调 API、不跨类）
FIXED = {
    "asteroid:4_vesta": "asteroid__4_vesta",      # 近球带巨坑
    "asteroid:pallas": "asteroid__pallas",        # 不规则深坑
    "asteroid:juno": "asteroid__juno",            # 近球浅色带坑
    "asteroid:chiron": "asteroid__chiron",        # 暗色半人马
    "asteroid__243_ida": "asteroid__243_ida",     # 蓝灰不规则
}


def new_batch_dims(item: dict) -> tuple[int, int, int, int]:
    f = r.seed_of(item, b"ast-form") % 10
    form = f % 6 if f >= 8 else f
    return (form, r.seed_of(item, b"ast-mat") % len(r.AST_MATERIALS),
            r.seed_of(item, b"ast-light") % len(r.AST_LIGHTS),
            r.seed_of(item, b"ast-bg") % len(r.AST_BG))


def is_normal_space_rock(path: Path) -> bool:
    """剔除画框、底部地面/行星弧、过亮大圆盘。"""
    if not is_clean_frame(path):
        return False
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((120, 160)), dtype=np.float32)
    lum = a.mean(axis=2)
    h, w = lum.shape
    bottom = lum[int(h * 0.82):, :]
    mid = lum[int(h * 0.35):int(h * 0.65), :]
    # 底部大面积明亮且平坦 → 像地表或行星弧
    if bottom.mean() > mid.mean() + 34 and float(bottom.std()) < 42:
        return False
    # 边缘出现极亮大弧（行星 limb）
    corner = np.concatenate([lum[:14, :].ravel(), lum[:, :14].ravel(), lum[:, -14:].ravel()])
    if float(np.percentile(corner, 95)) > 195 and float(corner.mean()) > 95:
        return False
    return True


def feat(path: Path) -> np.ndarray:
    """4×4×3 网格均值 + 主体包围盒形状/面积，作为视觉多样性特征。"""
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((160, 213)), dtype=np.float32)
    grid = np.array([a[y:y + 53, x:x + 40].mean(axis=(0, 1))
                     for y in (0, 53, 106, 159) for x in (0, 40, 80, 120)])
    lum = a.mean(axis=2)
    bg = float(np.median(np.concatenate([lum[:16, :16].ravel(), lum[:16, -16:].ravel(),
                                         lum[-16:, :16].ravel(), lum[-16:, -16:].ravel()])))
    fg = np.abs(lum - bg) > 26
    ys, xs = np.where(fg)
    if len(xs) > 200:
        bw, bh = (xs.max() - xs.min() + 1) / 160, (ys.max() - ys.min() + 1) / 213
        area = len(xs) / (160 * 213)
    else:
        bw, bh, area = 0.4, 0.4, 0.1
    return np.concatenate([grid.ravel() / 255.0, [bw * 2, bh * 2, min(area * 3, 1.5)]])


def build_pool() -> list[tuple[Path, np.ndarray]]:
    v5 = ROOT / "scripts/atlas-roster-v5.csv"
    by_key = {x["id"].replace(":", "__"): x
              for x in csv.DictReader(v5.open(encoding="utf-8-sig", newline=""))} if v5.exists() else {}
    pool = []
    for p in sorted(RAW.glob("asteroid__*.webp")):
        key = p.stem
        if key in BAD_NEW_IDS or key in BAD_OLD_IDS:
            continue
        item = by_key.get(key)
        if item and f"{item['subtype']}|{item['hint']}" != "|":
            form, mat, _, bg = new_batch_dims(item)
            if form in BAD_NEW_FORM or bg in BAD_NEW_BG or mat in BAD_NEW_MAT:
                continue
        if not is_normal_space_rock(p):
            continue
        pool.append((p, feat(p)))
    return pool


def assign(targets: list[dict], pool: list[tuple[Path, np.ndarray]]) -> dict[str, Path]:
    """为每张目标卡选择视觉差异最大的候选；已知真实特征优先锚定。"""
    vecs = np.stack([v for _, v in pool])
    used: set[int] = set()
    out: dict[str, Path] = {}
    by_stem = {p.stem: i for i, (p, _) in enumerate(pool)}

    for t in targets:
        stem = FIXED.get(t["id"])
        if stem and stem in by_stem and by_stem[stem] not in used:
            i = by_stem[stem]
            used.add(i)
            out[t["id"]] = pool[i][0]

    # 其余按 farthest-point 贪心，保证彼此差异最大；顺序按 ID 哈希打散
    rest = [t for t in targets if t["id"] not in out]
    rest.sort(key=lambda x: hashlib.md5(x["id"].encode()).hexdigest())
    for t in rest:
        if not used:
            chosen = 0
        else:
            # 选与已选集合最小距离最大的候选
            chosen, best = -1, -1.0
            for i, v in enumerate(vecs):
                if i in used:
                    continue
                d = float(np.linalg.norm(v - vecs[list(used)], axis=1).min())
                if d > best:
                    best, chosen = d, i
        used.add(chosen)
        out[t["id"]] = pool[chosen][0]
    return out


def main():
    targets = [x for x in csv.DictReader(CSV.open(encoding="utf-8-sig", newline=""))
               if x["category"] == "asteroid"]
    pool = build_pool()
    print(f"合格候选 {len(pool)} / {len(list(RAW.glob('asteroid__*.webp')))}")
    mapping = assign(targets, pool)
    assert len(set(mapping.values())) == len(targets), "出现重复用图"
    for t in targets:
        src = mapping[t["id"]]
        with Image.open(src) as im:
            big = im.convert("RGB").resize((768, 1024), Image.LANCZOS)
        thumb = big.resize((450, 600), Image.LANCZOS)
        big.save(ROOT / t["big"], "WEBP", quality=90, method=5)
        thumb.save(ROOT / t["thumb"], "WEBP", quality=88, method=5)
        print(f"{t['name']:10s} <- {src.stem}")


if __name__ == "__main__":
    main()
