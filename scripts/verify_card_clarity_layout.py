"""校验开卡/图鉴预览清晰度与全视口自适应布局（无模糊缩略图、无裁切重叠）。"""
import asyncio
import base64
import json
import os
import subprocess
import urllib.request
from pathlib import Path

import websockets

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT = Path(r"C:\Users\99432\AppData\Local\Temp")
PORT = 9261
BASE = os.environ.get("COSMIC_BASE", "http://127.0.0.1:6631")
SIZES = [(320, 568), (360, 640), (390, 844), (768, 1024), (1280, 800)]


async def main():
    p = subprocess.Popen(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
         f"--remote-debugging-port={PORT}", f"--user-data-dir={OUT / 'cdp_clarity'}",
         "--window-size=390,844", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                url = next(x["webSocketDebuggerUrl"] for x in tabs if x["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.25)
        async with websockets.connect(url, max_size=None) as w:
            i = 0
            async def c(method, params=None):
                nonlocal i
                i += 1
                await w.send(json.dumps({"id": i, "method": method, "params": params or {}}))
                while True:
                    r = json.loads(await w.recv())
                    if r.get("id") == i:
                        return r.get("result", {})
            await c("Page.enable")
            await c("Runtime.enable")
            ev = lambda e: c("Runtime.evaluate", {"expression": e, "returnByValue": True})

            for wd, ht in SIZES:
                await c("Emulation.setDeviceMetricsOverride",
                        {"width": wd, "height": ht, "screenWidth": wd, "screenHeight": ht,
                         "deviceScaleFactor": 1, "mobile": wd < 800})
                # 1) 卡片墙：网格无重叠、无横向溢出
                await c("Page.navigate", {"url": BASE + "/card.html"})
                await asyncio.sleep(0.55)
                grid = await ev("""(()=>{
                  const els=[...document.querySelectorAll('.card-item')].slice(0,24);
                  const b=els.map(e=>e.getBoundingClientRect());
                  let ov=0;
                  for(let a=0;a<b.length;a++)for(let k=a+1;k<b.length;k++){
                    const ix=Math.min(b[a].right,b[k].right)-Math.max(b[a].left,b[k].left);
                    const iy=Math.min(b[a].bottom,b[k].bottom)-Math.max(b[a].top,b[k].top);
                    if(ix>1&&iy>1) ov++;
                  }
                  return {ov, overflow: document.documentElement.scrollWidth-document.documentElement.clientWidth};
                })()""")
                v = grid["result"]["value"]
                assert v["ov"] == 0 and v["overflow"] == 0, f"card wall {wd}x{ht}: {v}"

                # 2) 图鉴预览弹层：始终升级到 768×1024 清晰图；关闭按钮在屏内；卡片不裁切
                await ev("openCard('moon:phobos')")
                await asyncio.sleep(0.55)
                modal = await ev("""(()=>{
                  const img=document.getElementById('cImg'), st=document.getElementById('cStage'),
                        cl=document.querySelector('.c-close'), mo=document.getElementById('cModal');
                  const r=st.getBoundingClientRect(), cr=cl.getBoundingClientRect();
                  return {src:img.currentSrc, nw:img.naturalWidth, nh:img.naturalHeight,
                          top:r.top, bottom:r.bottom, closeRight:cr.right, closeTop:cr.top,
                          scroll:mo.scrollHeight-mo.clientHeight,
                          canScroll:mo.scrollTop===0};
                })()""")
                v = modal["result"]["value"]
                assert v["nw"] == 768 and v["nh"] == 1024, f"modal blurry {wd}x{ht}: {v}"
                assert v["top"] >= 0 and v["closeTop"] >= 0 and v["closeRight"] <= wd, f"modal clipped {wd}x{ht}: {v}"
                assert v["bottom"] <= ht or v["scroll"] <= 40, f"modal overflow {wd}x{ht}: {v}"

                # 3) 开卡演出：清晰图 + 无裁切 + 无滚动裁顶
                await c("Page.navigate", {"url": BASE + "/word-test.html?track=qimeng&stage=1"})
                await asyncio.sleep(0.55)
                await ev("CARD_REVEAL.show(ATLAS.cards[0], function(){});")
                await asyncio.sleep(1.4)
                reveal = await ev("""(()=>{
                  const img=document.getElementById('crFrontImg'), st=document.querySelector('.cr-stage'),
                        veil=document.querySelector('.cr-veil');
                  const r=st.getBoundingClientRect();
                  return {src:img.currentSrc, nw:img.naturalWidth, nh:img.naturalHeight,
                          top:r.top, bottom:r.bottom, scroll:veil.scrollHeight-veil.clientHeight};
                })()""")
                v = reveal["result"]["value"]
                assert v["nw"] == 768 and v["nh"] == 1024, f"reveal blurry {wd}x{ht}: {v}"
                assert v["top"] >= 0 and (v["bottom"] <= ht or v["scroll"] <= 40), f"reveal clipped {wd}x{ht}: {v}"
                print(f"OK {wd}x{ht}  wall=0 overlap  modal=768x1024  reveal=768x1024  no clipping")

            # 4) 快速连发两张卡：旧卡 preload 不得覆盖新卡
            await c("Emulation.setDeviceMetricsOverride",
                    {"width": 390, "height": 844, "screenWidth": 390, "screenHeight": 844,
                     "deviceScaleFactor": 1, "mobile": True})
            await c("Page.navigate", {"url": BASE + "/word-test.html?track=qimeng&stage=1"})
            await asyncio.sleep(0.55)
            await ev("CARD_REVEAL.show(ATLAS.cards[0],function(){}); CARD_REVEAL.show(ATLAS.cards[200],function(){});")
            await asyncio.sleep(1.2)
            race = await ev("document.getElementById('crFrontImg').currentSrc")
            expect = await ev("ATLAS.cards[200].big")
            assert expect["result"]["value"] in race["result"]["value"], f"race: {race} vs {expect}"
            print("OK rapid show: no stale card overwrite")
            print("PASS: 开卡清晰度 + 全视口自适应布局验证通过")
    finally:
        p.terminate()


asyncio.run(main())
