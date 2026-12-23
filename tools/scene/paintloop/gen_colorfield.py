#!/usr/bin/env python3
"""从 site/bg.webp 降采样出「色场底染」数据（256×92 RGB，base64 文本），
写入 tools/scene/scene.src.js 里的 SC_FIELD_B64 常量（只替换那一行）。

用法：python3 tools/scene/paintloop/gen_colorfield.py
"""
import base64, pathlib, re
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "tools/scene/scene.src.js"
W, H = 256, 92

im = Image.open(ROOT / "site/bg.webp").convert("RGB").resize((W, H), Image.LANCZOS)
b64 = base64.b64encode(im.tobytes()).decode()
s = SRC.read_text()
line = 'var SC_FIELD_W=256, SC_FIELD_H=92, SC_FIELD_B64="%s";' % b64
if re.search(r'var SC_FIELD_W=256, SC_FIELD_H=92, SC_FIELD_B64="', s):
    s = re.sub(r'var SC_FIELD_W=256, SC_FIELD_H=92, SC_FIELD_B64="[^"]*";', line, s, count=1)
else:
    anchor = "var SC_RGB={},SC_BLOB={},SC_NOISE=null;"
    assert anchor in s
    s = s.replace(anchor, "/* ===== 色场底染：原图降采样 256×92 RGB（base64），由 tools/scene/paintloop/gen_colorfield.py 生成 ===== */\n" + line + "\n" + anchor, 1)
SRC.write_text(s)
print("embedded %d bytes b64 (raw %d)" % (len(b64), W * H * 3))
