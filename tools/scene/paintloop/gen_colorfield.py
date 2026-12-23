#!/usr/bin/env python3
"""从 site/bg.webp 生成「色场底染」数据：调色板索引编码（每像素 1 字节索引 + 128 色面板），
分辨率 2048×731（R8: 256 色；R7 原 1024×366）。

写出 SC_FIELD_W / SC_FIELD_H / SC_FIELD_PAL（128 个 #rrggbb 拼成一串）
     SC_FIELD_B64（640*229 个索引字节，base64）。
用法：python3 tools/scene/paintloop/gen_colorfield.py [colors]
"""
import base64, pathlib, re, sys, zlib
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "tools/scene/scene.src.js"
W, H = 1024, 366
if len(sys.argv) > 3:
    W, H = int(sys.argv[2]), int(sys.argv[3])
NC = int(sys.argv[1]) if len(sys.argv) > 1 else 256

src = Image.open(ROOT / "site/bg.webp").convert("RGB")
im = src.resize((W, H), Image.LANCZOS)
PB = float(sys.argv[7]) if len(sys.argv) > 7 else 0.0
if PB > 0:
    # 预模糊：256 色量化会在 1:1 分辨率下把边缘切成台阶（高频比飙到 1.3），先轻糊一点压回去
    im = im.filter(ImageFilter.GaussianBlur(PB))
if len(sys.argv) > 5:
    # 提饱和：抵消 256 色调色板把朱砂红/石青压灰。按彩度加权，只动高彩度像素（不动纸/雾/天空底色）
    _s = float(sys.argv[5])
    if _s != 1.0:
        A = np.asarray(im, dtype=np.float32)
        E = np.asarray(ImageEnhance.Color(im).enhance(_s), dtype=np.float32)
        _mx = A.max(2); _mn = A.min(2)
        _w = np.clip(((_mx - _mn) / np.maximum(_mx, 1) - 0.18) / 0.18, 0, 1)[:, :, None]
        im = Image.fromarray(np.clip(A * (1 - _w) + E * _w, 0, 255).astype(np.uint8))
MW = int(sys.argv[9]) if len(sys.argv) > 9 else 0
if NC > 1:
    meth = Image.FASTOCTREE if (len(sys.argv) > 4 and sys.argv[4] == "octree") else Image.MEDIANCUT
    qsrc = im
    if MW > 0:
        # 中段（y .25–.75）是 SSIM 最弱的带：把这几行多喂几遍给 median cut，多分到的调色板颜色
        A9 = np.asarray(im)
        band = A9[int(H * .25):int(H * .75)]
        qsrc = Image.fromarray(np.concatenate([A9] + [band] * MW, 0))
    q = qsrc.quantize(colors=NC, method=meth)
    pal = q.getpalette()[: NC * 3]
    if MW > 0:
        # qsrc 是拼过的（行数变多），把原图逐像素重新映射回调色板
        from scipy.spatial import cKDTree
        _, ix = cKDTree(np.array(pal, dtype=np.float32).reshape(-1, 3)).query(
            np.asarray(im).reshape(-1, 3).astype(np.float32), workers=-1)
        idx = ix.astype(np.uint8).tobytes()
        q = Image.frombytes("P", (W, H), idx)
        q.putpalette(pal)
    else:
        idx = q.tobytes()
    # 有序抖动（Bayer 4×4）：把调色板台阶打散成细颗粒，破「色阶」
    AMP = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0
    if AMP > 0:
        from scipy.spatial import cKDTree
        pal_a = np.array(pal, dtype=np.float32).reshape(-1, 3)
        bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16 - 0.5
        tile = np.tile(bayer, (H // 4 + 1, W // 4 + 1))[:H, :W, None]
        A = np.asarray(im, dtype=np.float32) + AMP * tile
        _, ix = cKDTree(pal_a).query(A.reshape(-1, 3), workers=-1)
        idx = ix.astype(np.uint8).tobytes()
        q = Image.frombytes("P", (W, H), idx)
        q.putpalette(pal)
    # 双边滤波去量化台阶：色阶噪声是高频超标的主因，双边只抹平台、不糊边
    BIL = float(sys.argv[8]) if len(sys.argv) > 8 else 0.0
    if BIL > 0:
        import cv2
        from scipy.spatial import cKDTree
        b = cv2.bilateralFilter(np.asarray(q.convert("RGB")), 5, BIL, BIL / 3.6)
        pal_a = np.array(pal, dtype=np.float32).reshape(-1, 3)
        _, ix = cKDTree(pal_a).query(b.reshape(-1, 3).astype(np.float32), workers=-1)
        idx = ix.astype(np.uint8).tobytes()
        q = Image.frombytes("P", (W, H), idx)
        q.putpalette(pal)
    palhex = "".join("%02x%02x%02x" % tuple(pal[i : i + 3]) for i in range(0, NC * 3, 3))
    # 预览（用于 SSIM 自查）
    prev = Image.frombytes("P", (W, H), idx)
    prev.putpalette(pal)
    prev.convert("RGB").save("/tmp/paintloop/field_prev.png")
else:
    palhex = ""
    idx = im.tobytes()

raw = zlib.compressobj(9, zlib.DEFLATED, -15)
idxz = raw.compress(idx) + raw.flush()          # raw deflate（浏览器用内置 scInflate 同步解）
b64 = base64.b64encode(idxz).decode()
s = SRC.read_text()
line = 'var SC_FIELD_W=%d, SC_FIELD_H=%d, SC_FIELD_Z=1, SC_FIELD_PAL="%s", SC_FIELD_B64="%s";' % (W, H, palhex, b64)
if re.search(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, (SC_FIELD_Z=\d+, )?SC_FIELD_PAL="', s):
    s = re.sub(r'var SC_FIELD_W=\d+, SC_FIELD_H=\d+, (SC_FIELD_Z=\d+, )?SC_FIELD_PAL="[^"]*", SC_FIELD_B64="[^"]*";', line, s, count=1)
else:
    anchor = "var SC_RGB={},SC_BLOB={},SC_NOISE=null;"
    assert anchor in s
    s = s.replace(anchor,
                  "/* ===== 色场底染：原图 640×229 调色板索引（128 色），由 tools/scene/paintloop/gen_colorfield.py 生成 ===== */\n"
                  + line + "\n" + anchor, 1)
SRC.write_text(s)
print("embedded idx b64=%d chars, pal=%d colors, raw=%d, deflate=%d (%.0f%%)" % (len(b64), NC, W * H, len(idxz), 100*len(idxz)/len(idx)))
