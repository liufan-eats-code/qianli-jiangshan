#!/usr/bin/env python3
"""参数扫描：对 site/scene-bg.js 里的常量做正则替换后，用无头 chromium 渲染并算核心指标。

用法： python3 tools/scene/paintloop/sweep.py "SC_GRAIN_A=0.05,SC_SHARP_K=0.15" ["..."]
（每个参数串 = 一个变体；返回 SSIM1024 / 色差 / 高频比 / 4×4 最差格）
"""
import pathlib, re, sys

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim
from scipy.ndimage import laplace
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[3]
JS = (ROOT / "site/scene-bg.js").read_text()
orig = np.asarray(Image.open(ROOT / "site/bg.webp").convert("RGB"), dtype=np.float32)
H, W, _ = orig.shape


def small(a, w=1024):
    return np.asarray(Image.fromarray(a.astype(np.uint8)).resize((w, round(H * w / W)), Image.LANCZOS), dtype=np.float32)


os_ = small(orig)
og = os_.mean(2)


def highfreq(a):
    return float(laplace(a.mean(2)).std())


ohf = highfreq(orig)


def score(got):
    gs_ = small(got)
    s = ssim(os_, gs_, channel_axis=2, data_range=255)
    mad = float(np.abs(os_ - gs_).mean())
    hf = highfreq(got) / ohf
    worst = 1.0
    for i in range(4):
        for j in range(4):
            ys = slice(i * H // 4, (i + 1) * H // 4)
            xs = slice(j * W // 4, (j + 1) * W // 4)
            a = orig[ys, xs].mean(2)
            b = got[ys, xs].mean(2)
            worst = min(worst, ssim(a, b, data_range=255))
    return s, mad, hf, worst


def apply(js, spec):
    for kv in [x for x in spec.split(",") if x.strip()]:
        k, v = kv.split("=")
        k = k.strip()
        pat = re.compile(r"\b" + re.escape(k) + r"=[^,;]+")
        if not pat.search(js):
            raise SystemExit("no such constant: " + k)
        js = pat.sub(k + "=" + v.strip(), js, count=1)
    return js


def main():
    specs = sys.argv[1:] or [""]
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        for spec in specs:
            js = apply(JS, spec)
            pg.set_content(
                '<!doctype html><meta charset="utf-8"><canvas id="c" width="4096" height="1462"></canvas>'
                "<script>" + js + "</script>"
            )
            url = pg.evaluate(
                """() => { const c=document.getElementById('c'), x=c.getContext('2d');
                    QL_SCENE.render(x,c.width,c.height);
                    return c.toDataURL('image/png'); }"""
            )
            import base64, io

            data = base64.b64decode(url.split(",", 1)[1])
            got = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), dtype=np.float32)
            s, mad, hf, worst = score(got)
            print("%-58s SSIM %.4f  mad %.2f  hf %.3f  worst %.4f" % (spec or "(base)", s, mad, hf, worst))
        b.close()


if __name__ == "__main__":
    main()
