"""低频调用本地豆包图生图，对 6 张真实星团原图做轻度 AI 润色。

参考原图来自 NASA / ESA / 真实天文摄影，仅增强光影与色彩层次，
保留真实恒星位置与星团结构。串行 + 间隔，避免触发限流。
"""
from __future__ import annotations

import io
import json
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
API = "http://127.0.0.1:9090/v1/images/edits"
MODEL = "doubao-image"
OUT = ROOT / "cosmos/cluster-raw/polished"
OUT.mkdir(parents=True, exist_ok=True)

STYLE = (
    "基于参考的真实星团天文照片做轻度 AI 润色：完整保留真实恒星位置、星团形态与疏密分布，"
    "增强星点辉光、冷暖色彩层次与深空蓝紫星云氛围，画面干净通透，电影级深空摄影质感，"
    "主体居中，四周留出自然星空，无文字、无水印、无边框、无标注、无人物"
)

SOURCES = {
    49: ("cosmos/cluster-raw/sources/49-m45.jpg",
         "昴星团 M45：蓝白色炽热年轻恒星与淡蓝反射星云，七姊妹清晰可辨"),
    50: ("cosmos/cluster-raw/sources/50-hyades.jpg",
         "毕星团：金牛座 V 形疏散星团，明亮橙白主星与密集背景星野"),
    51: ("cosmos/cluster-raw/sources/51-m44.jpg",
         "蜂巢星团 M44：NASA 斯必泽真实影像，蓝白亮星呈蜂巢状聚集"),
    52: ("cosmos/cluster-raw/sources/52-m7.jpg",
         "托勒密星团 M7：天蝎座尾部明亮蓝白疏散星团与银河星尘"),
    53: ("cosmos/cluster-raw/sources/53-m13.webp",
         "武仙座球状星团 M13：数万颗恒星向金白色核心高度聚集的球状星团"),
    54: ("cosmos/cluster-raw/sources/54-omegacen.jpg",
         "半人马座 ω 球状星团：哈勃真实影像，璀璨金白核心与密集恒星海"),
}


def fetch_img(url: str) -> Image.Image:
    with urllib.request.urlopen(url, timeout=120) as r:
        raw = r.read()
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    return im.crop((0, 0, w, int(h * 0.91)))  # 去底部豆包水印


def polish(no: int, src: Path, hint: str) -> None:
    dst = OUT / f"{no}.webp"
    if dst.exists():
        print(f"skip {no}", flush=True)
        return
    boundary = "----cosmicHanziClusterBoundary7MA4YWxkTrZu0gW"
    prompt = f"{hint}。{STYLE}"
    parts = []
    for name, value in (("prompt", prompt), ("size", "1024x1024"), ("model", MODEL)):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf8"))
    ct = "image/png" if src.suffix.lower() == ".png" else "image/jpeg"
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"ref{src.suffix}\"\r\n"
        f"Content-Type: {ct}\r\n\r\n".encode("utf8") + src.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf8"))
    body = b"".join(parts)
    req = urllib.request.Request(API, data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                url = json.loads(r.read().decode("utf8"))["data"][0]["url"]
            im = fetch_img(url)
            im.save(dst)
            print(f"OK {no} -> {dst.name} {im.size}", flush=True)
            return
        except Exception as e:
            msg = str(e)
            wait = 18 + 6 * attempt if any(k in msg for k in ("710022002", "访问频繁", "502", "429")) else 5 + 3 * attempt
            print(f"  {no} retry {attempt + 1}/6 in {wait}s: {msg[:110]}", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"polish failed for {no}")


def main():
    for i, (no, (rel, hint)) in enumerate(SOURCES.items()):
        src = (ROOT / rel).resolve() if not rel.startswith("..") else (ROOT / rel).resolve()
        if not src.exists():
            print(f"MISS {no} {src}")
            continue
        polish(no, src, hint)
        if i < len(SOURCES) - 1:
            time.sleep(6)  # 低频间隔


if __name__ == "__main__":
    main()
