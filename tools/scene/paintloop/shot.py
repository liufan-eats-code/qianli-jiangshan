#!/usr/bin/env python3
"""画师循环工具 1/3：把 site/scene-bg.js 渲染成 PNG（4096×1462），无头 chromium。

用法： python3 tools/scene/paintloop/shot.py [out.png] [width]
默认： /tmp/paintloop/got_full.png ；宽度默认 4096（整幅）。
改完 tools/scene/scene.src.js 后务必先 `python3 tools/scene/build_scene_bg.py`。
"""
import base64, pathlib, sys

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
JS = (ROOT / "site/scene-bg.js").read_text()
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/paintloop/got_full.png"
WD = int(sys.argv[2]) if len(sys.argv) > 2 else 4096
HT = round(WD * 1462 / 4096)
pathlib.Path(OUT).parent.mkdir(parents=True, exist_ok=True)

HTML = f"""<!doctype html><meta charset="utf-8">
<canvas id="c" width="{WD}" height="{HT}"></canvas>
<script>{JS}</script>"""

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.set_content(HTML)
    data = pg.evaluate(
        """() => { const c = document.getElementById('c');
             const ctx = c.getContext('2d');
             window.QL_SCENE.render(ctx, c.width, c.height);
             return c.toDataURL('image/png'); }"""
    )
    b.close()

pathlib.Path(OUT).write_bytes(base64.b64decode(data.split(",", 1)[1]))
print("wrote", OUT, WD, "x", HT)
