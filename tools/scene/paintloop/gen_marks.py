#!/usr/bin/env python3
"""从原图检测「树 / 红叶」的真实位置，写进 tools/scene/scene.src.js 的
SC_TREES（松树：[x,y,h] 世界坐标，y=树根）与 SC_REDS（红树：[x,y,r]）。

检测法：原图 1024 宽降采样 → luma<75 的连通域 = 深色树丛（松/杂树）；
       r-g>45 且 r>125 的连通域 = 朱砂红叶。
    连通域 bbox 高 → 树高；中心 → 树位。重叠的合并成一颗，取最大的。
用法：python3 tools/scene/paintloop/gen_marks.py
"""
import json, pathlib, re, sys

import numpy as np
from PIL import Image
from scipy.ndimage import find_objects, label

ROOT = pathlib.Path(__file__).resolve().parents[3]
SRC = ROOT / "tools/scene/scene.src.js"
im = Image.open(ROOT / "site/bg.webp").convert("RGB")
W, H = im.size
S = 1024
sh = round(H * S / W)
sm = np.asarray(im.resize((S, sh), Image.LANCZOS)).astype(np.float32)
lu = .299 * sm[:, :, 0] + .587 * sm[:, :, 1] + .114 * sm[:, :, 2]
rg = sm[:, :, 0] - sm[:, :, 1]
sc = W / S


def blobs(mask, hmin, hmax, amin, ratio):
    lab, n = label(mask)
    out = []
    for i, sl in enumerate(find_objects(lab)):
        ys, xs = sl
        h = ys.stop - ys.start
        w = xs.stop - xs.start
        area = int((lab[sl] == i + 1).sum())
        if h < hmin or h > hmax or area < amin or w > h * ratio:
            continue
        out.append([(xs.start + xs.stop) / 2 * sc, ys.stop * sc, h * sc, w * sc])
    return out


def merge(d):
    d.sort(key=lambda v: -v[2])
    keep = []
    for v in d:
        ok = True
        for k in keep:
            if abs(v[0] - k[0]) < max(k[2], v[2]) * 1.15 and abs(v[1] - k[1]) < max(k[2], v[2]) * 1.4:
                ok = False
                break
        if ok:
            keep.append(v)
    return keep


trees = merge(blobs(lu < 75, 6, 44, 14, 2.6))
reds = merge(blobs((rg > 55) & (sm[:, :, 0] > 120), 10, 40, 40, 2.2))
# 去掉红日（正圆大块）
reds = [r for r in reds if not (abs(r[0] - 2540) < 260 and abs(r[1] - 520) < 220)]
trees.sort(key=lambda v: v[0])
reds.sort(key=lambda v: v[0])

tj = json.dumps([[round(t[0]), round(t[1]), round(t[2])] for t in trees])
rj = json.dumps([[round(r[0]), round(r[1]), round(r[2])] for r in reds])
s = SRC.read_text()
for name, js in (("SC_TREES", tj), ("SC_REDS", rj)):
    pat = r"var %s=\[\[.*?\]\];" % name
    line = "var %s=%s;" % (name, js)
    if re.search(pat, s):
        s = re.sub(pat, line, s, count=1)
    else:
        anchor = "var SC_ENT=[], SC_SPR={}, SC_PINES=[], SC_BUILT=false;"
        assert anchor in s
        s = s.replace(anchor, anchor + "\n" + line, 1)
SRC.write_text(s)
print("trees=%d reds=%d" % (len(trees), len(reds)))
print("reds:", json.dumps([[round(r[0] / W, 3), round(r[1] / H, 3), round(r[2])] for r in reds]))
