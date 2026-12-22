#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 site/bg.webp 矢量化成 site/scene-data.js（P5 工具链）。

用法：
    python3 tools/vectorize/build_scene.py --preset compact
    python3 tools/vectorize/build_scene.py --preset balanced --no-ssim

产物：
    site/scene-data.js      window.SCENE_DATA = {w,h,paths:[[d,fill],...]}
                            路径已按 vtracer 的绘制顺序排好（后画的在上）。
    本文件打印一行统计；--stats 会追加写入 tools/vectorize/stats.json。

依赖：vtracer、Pillow、numpy；算 SSIM 还需 scikit-image 与 cairosvg（+libcairo2）。
"""
import argparse
import gzip
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "site", "bg.webp")
OUT_DEFAULT = os.path.join(ROOT, "site", "scene-data.js")
STATS = os.path.join(ROOT, "tools", "vectorize", "stats.json")

# vtracer 配置档：保真与体积的取舍（数值为 2026-12-22 实测，见 docs/REPORT-p5-replica.md）
PRESETS = {
    # 全保真档：≈97 万节点 / svg 21.6MB / gz 6MB / SSIM 0.881 —— 不建议上线
    "faithful": dict(color_precision=8),
    # 平衡档：≈23 万节点 / gz 866KB / SSIM 0.709
    "balanced": dict(filter_speckle=64, length_threshold=12, max_iterations=2,
                     color_precision=8, layer_difference=8),
    # 紧凑档：≈11.9 万节点 / gz 426KB / SSIM 0.672
    "compact": dict(filter_speckle=128, length_threshold=16, max_iterations=2,
                    color_precision=8),
    # 极简档：≈6.7 万节点 / gz 240KB / SSIM 0.644
    "minimal": dict(filter_speckle=256, length_threshold=16, max_iterations=2,
                    color_precision=8),
}

PATH_RE = re.compile(r'<path\s+d="([^"]+)"\s+fill="([^"]+)"')


def vectorize(cfg, svg_path):
    import vtracer
    vtracer.convert_file(SRC, svg_path, vtracer.Config(**cfg))
    svg = open(svg_path, encoding="utf-8").read()
    paths = PATH_RE.findall(svg)
    if not paths:  # 兜底：属性顺序不同的时候
        for tag in re.findall(r"<path[^>]*>", svg):
            d = re.search(r'd="([^"]+)"', tag)
            f = re.search(r'fill="([^"]+)"', tag)
            if d and f:
                paths.append((d.group(1), f.group(1)))
    nodes = sum(len(re.findall(r"[MLCQmlcq]", d)) for d, _ in paths)
    return paths, nodes


def write_js(paths, w, h, out_path):
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("// 由 tools/vectorize/build_scene.py 生成，勿手改。源图 site/bg.webp %dx%d。\n"
                % (w, h))
        f.write("window.SCENE_DATA={w:%d,h:%d,paths:[\n" % (w, h))
        for d, fill in paths:
            f.write('["%s","%s"],\n' % (d, fill))
        f.write("]};\n")


def ssim_pair(js_render_png, w, h):
    """返回 (全幅 SSIM, 1024 宽 SSIM)。"""
    import numpy as np
    from PIL import Image
    from skimage.metrics import structural_similarity as ssim
    orig = Image.open(SRC).convert("RGB")
    out = Image.open(js_render_png).convert("RGB")
    a = np.asarray(orig)
    b = np.asarray(out.resize(orig.size, Image.LANCZOS)) if out.size != orig.size else np.asarray(out)
    full = float(ssim(a, b, channel_axis=2, data_range=255))
    a2 = np.asarray(orig.resize((1024, round(1024 * h / w)), Image.LANCZOS))
    b2 = np.asarray(out.resize((1024, round(1024 * h / w)), Image.LANCZOS))
    small = float(ssim(a2, b2, channel_axis=2, data_range=255))
    return full, small


def render_svg(svg_path, w, h, out_png):
    import cairosvg
    cairosvg.svg2png(url=svg_path, write_to=out_png, output_width=w, output_height=h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="compact", choices=sorted(PRESETS))
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--no-ssim", action="store_true", help="跳过 cairosvg/skimage 渲染与 SSIM")
    ap.add_argument("--stats", action="store_true", help="把统计写入 tools/vectorize/stats.json")
    ap.add_argument("--keep-svg", default="", help="保留 vtracer svg 到该路径（调试用）")
    args = ap.parse_args()

    from PIL import Image
    w, h = Image.open(SRC).size
    json.dump({"preset": args.preset, "cfg": PRESETS[args.preset]}, sys.stderr)

    t0 = time.time()
    tmpdir = tempfile.mkdtemp(prefix="qsvg-")
    svg_path = args.keep_svg or os.path.join(tmpdir, "scene.svg")
    paths, nodes = vectorize(PRESETS[args.preset], svg_path)
    t_vec = time.time() - t0

    write_js(paths, w, h, args.out)
    raw = open(args.out, "rb").read()
    gz = len(gzip.compress(raw, 6))

    row = dict(preset=args.preset, nodes=nodes, paths=len(paths),
               js_bytes=len(raw), js_gz=gz, vectorize_s=round(t_vec, 1))
    if not args.no_ssim:
        png = os.path.join(tmpdir, "scene.png")
        render_svg(svg_path, w, h, png)
        full, small = ssim_pair(png, w, h)
        row["ssim"] = round(full, 4)
        row["ssim_1024"] = round(small, 4)

    print(json.dumps(row, ensure_ascii=False))
    if args.stats:
        try:
            cur = json.load(open(STATS, encoding="utf-8"))
        except Exception:
            cur = {}
        cur[args.preset] = row
        json.dump(cur, open(STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
