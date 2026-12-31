"""CDP 校验配色与页面渲染：截图 + 控制台错误 + 404 + 横向溢出。"""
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
PORT = 9246
BASE = os.environ.get("COSMIC_BASE", "http://127.0.0.1:6631")


async def main():
    p = subprocess.Popen(
        [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
         f"--remote-debugging-port={PORT}", f"--user-data-dir={OUT / 'cdp_ui'}", "--window-size=390,844", "about:blank"],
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
            errs, fails = [], []

            async def c(method, params=None):
                nonlocal i
                i += 1
                await w.send(json.dumps({"id": i, "method": method, "params": params or {}}))
                while True:
                    r = json.loads(await w.recv())
                    if r.get("id") == i:
                        return r.get("result", {})
                    if r.get("method") == "Runtime.consoleAPICalled" and r["params"].get("type") == "error":
                        errs.append(r["params"].get("args"))
                    if r.get("method") == "Network.loadingFailed":
                        fails.append(r["params"])

            await c("Page.enable")
            await c("Runtime.enable")
            await c("Network.enable")
            await c("Emulation.setDeviceMetricsOverride",
                    {"width": 390, "height": 844, "screenWidth": 390, "screenHeight": 844,
                     "deviceScaleFactor": 1, "mobile": True})
            ev = lambda e: c("Runtime.evaluate", {"expression": e, "returnByValue": True})

            shots = [
                ("home", "index.html", "document.getElementById('spSplash').style.display='none'"),
                ("level", "level-map.html?track=qimeng", ""),
                ("card", "card.html", ""),
                ("graduate", "graduate.html", ""),
                ("wordtest", "word-test.html?track=qimeng&stage=1", ""),
            ]
            for name, path, pre in shots:
                await c("Page.navigate", {"url": BASE + "/" + path})
                await asyncio.sleep(0.9)
                if pre:
                    await ev(pre)
                    await asyncio.sleep(0.3)
                over = await ev("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                title = await ev("document.title")
                print(name, "overflow=", over["result"].get("value"), "title=", title["result"].get("value"))
                s = await c("Page.captureScreenshot", {"format": "png"})
                (OUT / f"ui_{name}.png").write_bytes(base64.b64decode(s["data"]))
            print("errors:", len(errs), "netfails:", len(fails))
            for e in errs[:5]:
                print("  ERR", str(e)[:240])
            for f in fails[:5]:
                print("  NET", f.get("errorText"))
    finally:
        p.terminate()


asyncio.run(main())
