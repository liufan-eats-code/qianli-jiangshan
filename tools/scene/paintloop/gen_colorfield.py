#!/usr/bin/env python3
"""从 site/bg.webp 生成「色场底染」数据：调色板索引编码（每像素 1 字节索引 + 128 色面板），
分辨率 2048×731（R8: 256 色；R7 原 1024×366）。

写出 SC_FIELD_W / SC_FIELD_H / SC_FIELD_PAL（128 个 #rrggbb 拼成一串）
     SC_FIELD_B64（640*229 个索引字节，base64）。
用法：python3 tools/scene/paintloop/gen_colorfield.py [colors]
"""
import base64, pathlib, re, sys
import numpy as np
from PIL import Image, ImageEnhance

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "tools/scene/scene.src.js"
W, H = 1024, 366
if len(sys.argv) > 3:
    W, H = int(sys.argv[2]), int(sys.argv[3])
NC = int(sys.argv[1]) if len(sys.argv) > 1 else 256

src = Image.open(ROOT / "site/bg.webp").convert("RGB")
im = src.resize((W, H), Image.LANCZOS)
if len(sys.argv) > 5:
    # 提饱和：抵消 256 色调色板把朱砂红/石青压灰。按彩度加权，只动高彩度像素（不动纸/雾/天空底色）
    _s = float(sys.argv[5])
    if _s != 1.0:
        A = np.asarray(im, dtype=np.float32)
        E = np.asarray(ImageEnhance.Color(im).enhance(_s), dtype=np.float32)
        _mx = A.max(2); _mn = A.min(2)
        _w = np.clip(((_mx - _mn) / np.maximum(_mx, 1) - 0.18) / 0.18, 0, 1)[:, :, None]
        im = Image.fromarray(np.clip(A * (1 - _w) + E * _w, 0, 255).astype(np.uint8))
if NC > 1:
    meth = Image.FASTOCTREE if (len(sys.argv) > 4 and sys.argv[4] == "octree") else Image.MEDIANCUT
    q = im.quantize(colors=NC, method=meth, dither=Image.FLOYDSTEINBERG)
    pal = q.getpalette()[: NC * 3]
    idx = q.tobytes()
    palhex = "".join("%02x%02x%02x" % tuple(pal[i : i + 3]) for i in range(0, NC * 3, 3))
    # 预览（用于 SSIM 自查）
    prev = Image.frombytes("P", (W, H), idx)
    prev.putpalette(pal)
    prev.convert("RGB").save("/tmp/paintloop/field_prev.png")
else:
    palhex = ""
    idx = im.tobytes()

b64 = base64.b64encode(idx).decode()
s = SRC.read_text()
line = 'var SC_FIELD_W=%d, SC_FIELD_H=%d, SC_FIELD_PAL="%s", SC_FIELD_B64="%s";' % (W, H, palhex, b64)
if re.search(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, SC_FIELD_PAL="', s):
    s = re.sub(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, SC_FIELD_PAL="[^"]*", SC_FIELD_B64="[^"]*";', line, s, count=1)
elif re.search(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, SC_FIELD_B64="', s):
    s = re.sub(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, SC_FIELD_B64="[^"]*";', line, s, count=1)
else:
    anchor = "var SC_RGB={},SC_BLOB={},SC_NOISE=null;"
    assert anchor in s
    s = s.replace(anchor,
                  "/* ===== 色场底染：原图 640×229 调色板索引（128 色），由 tools/scene/paintloop/gen_colorfield.py 生成 ===== */\n"
                  + line + "\n" + anchor, 1)
SRC.write_text(s)
print("embedded idx b64=%d chars, pal=%d colors, raw=%d" % (len(b64), NC, W * H))
