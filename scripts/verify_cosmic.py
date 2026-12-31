"""Chrome CDP 验证 cosmic-hanzi 全站：死链、控制台、卡片/勋章数据与截图。"""
from __future__ import annotations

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
BASE = os.environ.get("COSMIC_BASE", "http://127.0.0.1:6631")
PORT = 9238
PAGES = ["index.html", "card.html", "medal.html", "level-map.html?track=qimeng",
         "word-test.html?track=qimeng&stage=1", "profile.html", "library.html",
         "graduate.html", "settings.html", "usage.html", "wrongbook.html"]


async def main():
    p = subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
                          f"--remote-debugging-port={PORT}",
                          f"--user-data-dir={OUT / 'cdp_cosmic'}", "--window-size=390,844", "about:blank"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    errors, bad_urls = [], []
    try:
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2))
                ws_url = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
                break
            except Exception:
                await asyncio.sleep(0.25)
        async with websockets.connect(ws_url, max_size=None) as ws:
            seq = 0
            events = []

            async def c(method, params=None):
                nonlocal seq
                seq += 1
                await ws.send(json.dumps({"id": seq, "method": method, "params": params or {}}))
                while True:
                    r = json.loads(await ws.recv())
                    if r.get("id") == seq:
                        return r.get("result", {})
                    events.append(r)

            async def ev(expr):
                r = await c("Runtime.evaluate", {"expression": expr, "returnByValue": True})
                return r.get("result", {}).get("value")

            await c("Page.enable")
            await c("Runtime.enable")
            await c("Network.enable")
            await c("Emulation.setDeviceMetricsOverride",
                    {"width": 390, "height": 844, "screenWidth": 390, "screenHeight": 844,
                     "deviceScaleFactor": 1, "mobile": True})

            for path in PAGES:
                events.clear()
                await c("Page.navigate", {"url": f"{BASE}/{path}"})
                await asyncio.sleep(0.9)
                await ev("(()=>{var s=document.getElementById('spSplash');if(s)s.style.display='none';})()")
                await asyncio.sleep(0.4)
                info = await ev("""JSON.stringify({
                  title: document.title,
                  imgs: [...document.images].filter(i=>i.getAttribute('src')&&!i.src.startsWith('data:')).length,
                  broken: [...document.images].filter(i=>i.getAttribute('src')&&i.complete&&i.naturalWidth===0).map(i=>i.getAttribute('src')),
                  overflow: document.documentElement.scrollWidth > window.innerWidth + 2,
                  cards: window.HERO_CARDS ? window.HERO_CARDS.length : 0,
                  medals: window.MEDALS ? window.MEDALS.length : 0,
                  types: window.COSMIC_TYPES ? window.COSMIC_TYPES.length : 0
                })""")
                d = json.loads(info or "{}")
                netbad = [e["params"]["response"]["url"] for e in events
                          if e.get("method") == "Network.responseReceived"
                          and e["params"]["response"]["status"] >= 400]
                conbad = [e["params"]["args"] for e in events
                          if e.get("method") == "Runtime.consoleAPICalled"
                          and e["params"].get("type") == "error"]
                print(f"{path:38s} imgs={d.get('imgs',0):3d} broken={len(d.get('broken',[]))} "
                      f"overflow={d.get('overflow')} cards={d.get('cards')} medals={d.get('medals')} "
                      f"net4xx={len(netbad)} consoleErr={len(conbad)}")
                if d.get("broken"):
                    print("   BROKEN:", d["broken"][:6])
                if netbad:
                    print("   NET:", netbad[:6])
                    bad_urls += netbad
                if conbad:
                    print("   ERR:", str(conbad)[:300])
                    errors += conbad

                if path.startswith("index.html"):
                    shot = await c("Page.captureScreenshot", {"format": "png"})
                    (OUT / "cosmic_home.png").write_bytes(base64.b64decode(shot["data"]))
                if path.startswith("card.html"):
                    secs = await ev("document.querySelectorAll('.hero-sec').length")
                    items = await ev("document.querySelectorAll('.card-item').length")
                    print("   CARD WALL sections=", secs, "items=", items)
                    order = await ev("""(()=>{
                      var t=window.COSMIC_TYPES||[], c=window.HERO_CARDS||[];
                      var okType=true, okItem=true;
                      for(var i=1;i<t.length;i++) if(c[(i-1)*6+5].radiusKm > c[i*6+5].radiusKm) okType=false;
                      for(var i=0;i<c.length;i+=6) for(var j=1;j<6;j++) if(c[i+j-1].radiusKm > c[i+j].radiusKm) okItem=false;
                      return JSON.stringify({types:t.map(x=>x.name), okType:okType, okItem:okItem,
                        unique:new Set(c.map(x=>x.name)).size, astroLinks:c.filter(x=>/astro-blog-eqt/.test(x.astroUrl)).length});
                    })()""")
                    print("   ORDER:", order)
                    await ev("document.querySelector('.card-item').click()")
                    await asyncio.sleep(0.3)
                    print("   CARD POPUP:", await ev("document.getElementById('cInfo').innerText"))
                    shot = await c("Page.captureScreenshot", {"format": "png"})
                    (OUT / "cosmic_card.png").write_bytes(base64.b64decode(shot["data"]))
                if path.startswith("word-test.html"):
                    shot = await c("Page.captureScreenshot", {"format": "png"})
                    (OUT / "cosmic_test.png").write_bytes(base64.b64decode(shot["data"]))

    finally:
        p.terminate()
    print("SUMMARY bad_urls=", len(bad_urls), "console_errors=", len(errors))


if __name__ == "__main__":
    asyncio.run(main())
