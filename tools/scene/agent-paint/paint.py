#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
青绿山水长卷 · 程序化绘制 v2
4096 x 1462, 暖金绢地 + 石青石绿山 + 白雾 + 朱日 + 白鹤
route: pure Python (numpy + PIL), layered alpha compositing + supersampled vector overlay
"""
import math, time, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 4096, 1462
WL = 975
OUT = "/tmp/paint-agent/render_v2.png"
T0 = time.time()

rng = np.random.default_rng(20261223)

def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0 + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)

def noise1(n, cells, r):
    cells = max(2, int(cells))
    pts = r.normal(0, 1, cells + 2).astype(np.float32)
    xs = np.linspace(0, cells, n, endpoint=False)
    i = xs.astype(int); f = xs - i; f = f * f * (3 - 2 * f)
    return pts[i] * (1 - f) + pts[i + 1] * f

def noise2(h, w, ny, nx, r):
    small = r.normal(0, 1, (max(2, int(ny)), max(2, int(nx)))).astype(np.float32)
    im = Image.fromarray(small, mode="F").resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32)

def cmap(t, stops, N=1024):
    ts = np.array([st[0] for st in stops], np.float32)
    cols = np.array([st[1] for st in stops], np.float32)
    grid = np.linspace(0, 1, N, dtype=np.float32)
    lut = np.stack([np.interp(grid, ts, cols[:, k]) for k in range(3)], -1).astype(np.float32)
    idx = np.clip(np.asarray(t, np.float32) * (N - 1), 0, N - 1).astype(np.int32)
    return lut[idx]

class Canvas:
    def __init__(self, box, ss=2):
        x0, y0, x1, y1 = box
        x0 = max(0, int(x0)); y0 = max(0, int(y0)); x1 = min(W, int(x1)); y1 = min(H, int(y1))
        self.box = (x0, y0, x1, y1)
        self.ss = ss; self.ox = x0; self.oy = y0
        self.img = Image.new("RGBA", ((x1 - x0) * ss, (y1 - y0) * ss), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    def _p(self, pts):
        ox, oy, ss = self.ox, self.oy, self.ss
        return [((x - ox) * ss, (y - oy) * ss) for (x, y) in pts]

    @staticmethod
    def _c(col):
        return tuple(col) if len(col) == 4 else (col[0], col[1], col[2], 255)

    def line(self, pts, col, w=2.0):
        self.d.line(self._p(pts), fill=self._c(col), width=max(1, int(round(w * self.ss))), joint="curve")

    def poly(self, pts, col):
        self.d.polygon(self._p(pts), fill=self._c(col))

    def ell(self, cx, cy, rx, ry, col):
        ss = self.ss
        self.d.ellipse([((cx - rx) - self.ox) * ss, ((cy - ry) - self.oy) * ss,
                        ((cx + rx) - self.ox) * ss, ((cy + ry) - self.oy) * ss], fill=self._c(col))

    def arc(self, cx, cy, rx, ry, a0, a1, col, w=2.0):
        ss = self.ss
        self.d.arc([((cx - rx) - self.ox) * ss, ((cy - ry) - self.oy) * ss,
                    ((cx + rx) - self.ox) * ss, ((cy + ry) - self.oy) * ss],
                   a0, a1, fill=self._c(col), width=max(1, int(round(w * self.ss))))

    def stamp(self, img, blur=0.0):
        x0, y0, x1, y1 = self.box
        im = self.img
        if blur > 0:
            im = im.filter(ImageFilter.GaussianBlur(blur * self.ss))
        if self.ss != 1:
            im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        arr = np.asarray(im, dtype=np.float32)
        a = arr[..., 3:4] / 255.0
        dst = img[y0:y1, x0:x1]
        img[y0:y1, x0:x1] = dst * (1 - a) + arr[..., :3] * a

# ----------------------------------------------------------------------------
# 1. 绢底
# ----------------------------------------------------------------------------
yy = np.arange(H, dtype=np.float32)[:, None]
xx = np.arange(W, dtype=np.float32)[None, :]

paper_stops = [(0.00, (232, 198, 141)), (0.05, (243, 212, 157)), (0.20, (247, 215, 159)),
               (0.42, (245, 213, 161)), (0.62, (243, 213, 166)), (0.80, (243, 215, 172)),
               (1.00, (239, 210, 167))]
img = np.empty((H, W, 3), np.float32)
ty = (yy[:, 0] / H)
for k in range(3):
    img[..., k] = np.interp(ty, [s[0] for s in paper_stops], [s[1][k] for s in paper_stops])[:, None]

grain = rng.standard_normal((H, W), dtype=np.float32)
weave = (np.sin(xx * 2.094) * np.sin(yy * 2.094)).astype(np.float32)
fiber = noise2(H, W, 420, 70, rng)
blotch = noise2(H, W, 9, 26, rng)
img += (grain * 1.7 + weave * 1.2 + fiber * 2.6 + blotch * 3.2)[..., None]
img[..., 0] += blotch * 1.2

# ----------------------------------------------------------------------------
# 2. 天空淡云
# ----------------------------------------------------------------------------
def wisp(cv, x, y, L, amp, alpha, col, r, width=2.6):
    ph = r.uniform(0, 6.28); ph2 = r.uniform(0, 6.28)
    pts = [(x + t * L, y + amp * math.sin(t * 2.3 + ph) + 0.35 * amp * math.sin(t * 5.1 + ph2))
           for t in np.linspace(0, 1, 44)]
    cv.line(pts, col + (alpha,), width)
    ex, ey = pts[-1]
    cr = max(10.0, L * 0.085)
    sp = [(ex + cr * (1 - t / (2 * math.pi * 1.62)) * math.cos(t + 0.6),
           ey - cr * (1 - t / (2 * math.pi * 1.62)) * math.sin(t + 0.6) * 0.85)
          for t in np.linspace(0, 2 * math.pi * 1.35, 46)]
    cv.line(sp, col + (alpha + 6,), width)
    pts2 = [(p[0] + 28, p[1] - amp * 0.45) for p in pts[:30]]
    cv.line(pts2, (222, 188, 132) + (int(alpha * 0.55),), width * 0.8)

r = random.Random(7)
cv = Canvas((0, 0, W, 560), ss=1)
cloud_specs = [(120, 210, 420, 20), (640, 130, 520, 26), (1300, 250, 380, 16),
               (1620, 120, 480, 22), (2200, 300, 420, 18), (2500, 150, 500, 24),
               (2860, 80, 420, 18), (3120, 430, 380, 14), (3760, 240, 400, 20),
               (300, 400, 460, 18), (900, 470, 400, 14), (2050, 440, 360, 14),
               (2780, 470, 420, 16), (90, 60, 360, 16), (3960, 480, 320, 12),
               (3500, 180, 440, 20), (3760, 60, 380, 14), (2280, 210, 420, 18),
               (560, 330, 400, 18), (1700, 330, 380, 14), (3180, 300, 360, 14)]
for (cx0, cy0, L, amp) in cloud_specs:
    wisp(cv, cx0, cy0, L, amp, r.randint(40, 62), (253, 242, 218), r, 2.4)
    for k in range(r.randint(1, 3)):
        wisp(cv, cx0 + r.uniform(-80, 120), cy0 + r.uniform(22, 46), L * r.uniform(0.5, 0.8),
             amp * 0.8, r.randint(24, 42), (226, 192, 138), r, 1.8)
cv.stamp(img, blur=0.8)

# ----------------------------------------------------------------------------
# 3. 朱日
# ----------------------------------------------------------------------------
SX, SY, SR = 3392, 330, 108
R0 = int(SR * 5.2)
sx0, sx1 = max(0, SX - R0), min(W, SX + R0)
sy0, sy1 = max(0, SY - R0), min(H, SY + R0)
sub = img[sy0:sy1, sx0:sx1]
wdx = np.arange(sx0, sx1, dtype=np.float32)[None, :] - SX
wdy = np.arange(sy0, sy1, dtype=np.float32)[:, None] - SY
rd = np.sqrt(wdx * wdx + wdy * wdy)
glow = np.exp(-(rd / (SR * 2.1)) ** 2) * 0.52 + np.exp(-(rd / (SR * 4.8)) ** 2) * 0.28
ga = np.clip(glow, 0, 0.72)[..., None]
sub = sub * (1 - ga) + np.array([252, 218, 152], np.float32) * ga
disc = (1 - smoothstep(SR - 5, SR + 6, rd))[..., None] * 0.94
sun_col = cmap(np.clip(rd / SR, 0, 1), [(0.0, (204, 78, 54)), (0.55, (222, 106, 62)), (1.0, (241, 172, 100))])
sub = sub * (1 - disc) + sun_col * disc
hl = (np.exp(-((rd / (SR * 0.62)) ** 2)) * 0.10)[..., None]
img[sy0:sy1, sx0:sx1] = sub * (1 - hl) + np.array([252, 206, 140], np.float32) * hl

# ----------------------------------------------------------------------------
# 4. 白鹤
# ----------------------------------------------------------------------------
def draw_crane(cv, cx, cy, s, ang, up_e, dn_e, rr):
    ca, sa = math.cos(ang), math.sin(ang)
    def T(p):
        return (cx + (p[0] * ca - p[1] * sa) * s, cy + (p[0] * sa + p[1] * ca) * s)
    def L(pts, col, w):
        cv.line([T(p) for p in pts], col, max(1.0, w * s))
    def P(pts, col):
        cv.poly([T(p) for p in pts], col)

    white = (250, 246, 234); shade = (222, 216, 200)
    blk = (44, 40, 37); red = (190, 60, 42)

    # ---- 远翼（向上）----
    ue = up_e
    uw = [(0.10, -0.08), (0.02, -0.30 * ue - 0.04), (-0.10, -0.60 * ue - 0.06), (-0.24, -0.90 * ue - 0.08),
          (-0.33, -0.86 * ue - 0.06), (-0.30, -0.62 * ue - 0.04), (-0.16, -0.40 * ue), (-0.02, -0.16)]
    P(uw, shade)
    # 羽毛尖（黑）
    ub = [(-0.30, -0.66 * ue - 0.05), (-0.24, -0.90 * ue - 0.08), (-0.33, -0.86 * ue - 0.06), (-0.36, -0.72 * ue - 0.05)]
    P(ub, blk)
    # 翼前缘黑边
    L([(0.10, -0.09), (-0.02, -0.34 * ue), (-0.14, -0.66 * ue - 0.06)], (120, 112, 100), 0.022)

    # ---- 近翼（向下 / 半展）----
    de = dn_e
    dw = [(0.08, -0.04), (0.02, 0.20 * de + 0.02), (0.0, 0.46 * de + 0.05), (-0.14, 0.68 * de + 0.06),
          (-0.26, 0.64 * de + 0.05), (-0.16, 0.44 * de + 0.03), (0.02, 0.22 * de), (0.16, 0.02)]
    P(dw, white)
    db = [(-0.10, 0.48 * de + 0.03), (-0.14, 0.68 * de + 0.06), (-0.26, 0.64 * de + 0.05), (-0.24, 0.48 * de + 0.04)]
    P(db, blk)

    # ---- 腿 ----
    L([(-0.34, 0.02), (-0.86, 0.10)], (104, 90, 74), 0.030)
    L([(-0.34, 0.05), (-0.80, 0.17)], (104, 90, 74), 0.022)

    # ---- 身 ----
    body = [(-0.42, 0.00), (-0.28, -0.09), (-0.04, -0.13), (0.20, -0.11), (0.40, -0.04),
            (0.40, 0.04), (0.18, 0.10), (-0.10, 0.11), (-0.30, 0.09), (-0.43, 0.05)]
    P(body, white)
    P([(-0.28, 0.08), (-0.04, 0.11), (0.16, 0.09), (0.00, 0.02), (-0.26, 0.01)], shade)

    # ---- 颈（细长）----
    neck = [(0.30, -0.07), (0.46, -0.08), (0.66, -0.10), (0.86, -0.15), (1.04, -0.24), (1.10, -0.27)]
    L(neck, white, 0.062)
    L([(0.36, -0.05), (0.62, -0.08), (0.86, -0.13)], shade, 0.026)
    # ---- 头 ----
    hx, hy = 1.13, -0.28
    c = T((hx, hy)); cv.ell(c[0], c[1], 0.060 * s, 0.048 * s, white)
    c2 = T((hx - 0.015, hy - 0.042)); cv.ell(c2[0], c2[1], 0.030 * s, 0.026 * s, red)
    c3 = T((hx + 0.02, hy + 0.0)); cv.ell(c3[0], c3[1], 0.010 * s, 0.010 * s, (46, 40, 36))
    L([(1.17, -0.292), (1.36, -0.325)], (66, 56, 48), 0.026)

cranes = [(1052, 470, 118, -0.135, 1.05, 0.95), (1330, 440, 104, -0.10, 0.62, 1.00),
          (1602, 408, 112, -0.150, 0.90, 0.55), (1872, 376, 98, -0.085, 0.55, 0.72),
          (2136, 348, 110, -0.125, 1.10, 1.00)]
for (cxx, cyy, sz, ang, ue, de) in cranes:
    box = (cxx - 2.1 * sz, cyy - 1.7 * sz, cxx + 2.1 * sz, cyy + 1.4 * sz)
    cvs = Canvas(box, ss=2)
    draw_crane(cvs, cxx, cyy, sz, ang, ue, de, r)
    cvs.stamp(img)

print("sky done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 5. 山
# ----------------------------------------------------------------------------
def massif(x0, x1, base, peaks, seed, jag=0.18, rough=0.05, taper=0.0):
    xs = np.arange(max(0, x0), min(W, x1), dtype=np.float32)
    Hh = np.zeros(len(xs), np.float32)
    for (c, wl, wr, hgt, p) in peaks:
        u = np.where(xs < c, (xs - c) / wl, (xs - c) / wr)
        prof = np.clip(1 - np.abs(u), 0, 1) ** p
        Hh = np.maximum(Hh, hgt * prof)
    rg = np.random.default_rng(seed)
    r1 = 1 - np.abs(noise1(len(xs), max(3, (x1 - x0) / 62), rg))
    r2 = 1 - np.abs(noise1(len(xs), max(3, (x1 - x0) / 24), rg))
    Hh = Hh * (1 - jag * 0.5 + jag * (0.62 * r1 + 0.38 * r2))
    Hh = Hh * (1 + rough * noise1(len(xs), max(3, (x1 - x0) / 30), rg))
    tL, tR = (taper, taper) if not isinstance(taper, (tuple, list)) else taper
    if tL > 0:
        Hh = Hh * smoothstep(x0, x0 + tL, xs)
    if tR > 0:
        Hh = Hh * (1 - smoothstep(x1 - tR, x1, xs))
    return xs, base - Hh, Hh

CM_MAIN = [(0.00, (24, 66, 104)), (0.08, (32, 80, 110)), (0.18, (44, 98, 112)), (0.30, (60, 114, 114)),
           (0.42, (78, 126, 112)), (0.54, (96, 134, 106)), (0.66, (116, 138, 100)),
           (0.76, (140, 142, 100)), (0.85, (166, 150, 110)), (0.93, (192, 178, 136)), (1.00, (212, 198, 160))]

CM_FAR = [(0.00, (104, 142, 144)), (0.30, (122, 156, 148)), (0.60, (146, 168, 148)),
          (0.82, (176, 180, 152)), (1.00, (210, 198, 168))]
CM_FAR2 = [(0.00, (146, 174, 168)), (0.5, (168, 186, 170)), (1.00, (220, 206, 176))]
CM_NEAR = [(0.00, (40, 66, 56)), (0.20, (54, 80, 62)), (0.40, (72, 92, 64)),
           (0.60, (98, 102, 68)), (0.80, (134, 118, 80)), (1.00, (172, 152, 110))]

def paint_range(img, xs, top, base, ymin, stops, alpha0=0.96, fade_frac=0.30, seed=1, tvar=0.06,
                sat=1.12, shk=0.085):
    x0 = int(xs[0]); x1 = int(xs[-1]) + 1
    y0 = max(0, int(np.floor(float(top.min()))) - 3); y1 = int(min(base, H))
    h = y1 - y0; w = x1 - x0
    rg = np.random.default_rng(seed)
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]
    mask = (ys >= top[None, :])
    t = np.broadcast_to((ys - ymin) / max(1.0, (base - ymin)), (h, w)).copy()
    tex = noise2(h, w, max(3, h // 30), max(3, w // 30), rg)
    tex2 = noise2(h, w, max(3, h // 8), max(3, w // 8), rg)
    t = t + 0.050 * tex + 0.026 * tex2 + tvar * noise1(w, max(3, w / 260), rg)[None, :]
    rgb = cmap(t, stops) * (1.0 + 0.045 * tex2)[..., None]
    g = np.gradient(top)
    gs = np.clip(-g / (np.abs(g).max() + 1e-6), -1, 1) * 1.6
    rgb = rgb * (1.0 + shk * np.clip(gs, -1, 1))[None, :, None]
    mm = rgb.mean(axis=-1, keepdims=True)
    rgb = mm + (rgb - mm) * sat
    a = np.full((h, w), alpha0, np.float32)
    a *= (1.0 - smoothstep(base - fade_frac * (base - ymin), base, ys))
    a *= mask
    sub = img[y0:y1, x0:x1]
    img[y0:y1, x0:x1] = sub * (1 - a[..., None]) + rgb * a[..., None]

def pine(cv, x, y, h, r, tint=0, alpha=215):
    cv.line([(x, y), (x + r.uniform(-0.04, 0.04) * h, y - h * 0.62)], (58, 46, 36, 200), max(1.4, h * 0.05))
    g0 = [(32, 56, 42), (40, 64, 44), (48, 70, 46)][tint % 3]
    for i in range(6):
        w = h * (0.64 - 0.085 * i) * (0.86 + 0.26 * r.random())
        cy = y - h * (0.245 + 0.133 * i)
        sh = -6 + 3 * i
        cv.ell(x + r.uniform(-0.13, 0.13) * w, cy, w, w * 0.29,
               (g0[0] + sh, g0[1] + sh, g0[2] + sh, alpha))
        cv.ell(x + r.uniform(-0.2, 0.2) * w, cy - 0.10 * w, w * 0.42, w * 0.16,
               (g0[0] + sh + 9, g0[1] + sh + 9, g0[2] + sh + 6, alpha))
    cv.ell(x, y - h * 0.96, h * 0.09, h * 0.11, (g0[0] + 8, g0[1] + 8, g0[2] + 6, alpha - 14))

def detail_mountain(img, xs, top, base, r, ink_alpha=150, nstroke=700, nstrata=110,
                    npine=90, ndot=140, ink=(46, 40, 34), pine_scale=1.0, spine=(), halo=True):
    x0 = int(xs[0]); x1 = int(xs[-1]) + 1
    y0 = max(0, int(np.floor(float(top.min()))) - 8); y1 = min(int(base) + 3, H)
    cv = Canvas((x0, y0, x1, y1), ss=2)
    n = len(xs)
    runs = []; cur = []
    for i in range(n):
        if base - float(top[i]) > 16:
            cur.append((float(xs[i]), float(top[i])))
        else:
            if len(cur) > 2:
                runs.append(cur)
            cur = []
    if len(cur) > 2:
        runs.append(cur)
    for run in runs:
        cv.line(run, ink + (ink_alpha,), 3.1)
        if halo:
            cv.line([(p[0], p[1] + 4.5) for p in run], (226, 232, 214, 52), 2.0)
    for (c, ht) in spine:
        pts = []
        for t in np.linspace(0, 1, 14):
            xk = c + t * ht * 0.26
            jj = int(np.clip(xk - x0, 1, n - 2))
            pts.append((xk, top[jj] + t * t * ht * 0.60))
        cv.line(pts, ink + (int(ink_alpha * 0.7),), 2.0)
    # 短皴
    for _ in range(nstroke):
        j = r.randint(3, n - 4)
        hgt = base - top[j]
        if hgt < 16:
            continue
        d = r.uniform(3, 0.72 * hgt)
        x = float(xs[j]); y = float(top[j] + d)
        sl = (top[j + 2] - top[j - 2]) / 4.0
        ux = sl * 0.5 + r.gauss(0, 0.32); uy = 1.0
        nn_ = math.hypot(ux, uy); ux /= nn_; uy /= nn_
        Ls = r.uniform(7, 23)
        if r.random() < 0.74:
            col = (30, 56, 60, r.randint(28, 60))
        else:
            col = (208, 214, 196, r.randint(24, 50))
        cv.line([(x, y), (x + ux * Ls, y + uy * Ls)], col, r.uniform(1.2, 2.1))
    # 崖面竖劈
    for _ in range(max(6, nstroke // 5)):
        j = r.randint(3, n - 4)
        hgt = base - top[j]
        if hgt < 50:
            continue
        d = r.uniform(0.04, 0.62 * hgt)
        x = float(xs[j]); y = float(top[j] + d)
        sl = (top[j + 2] - top[j - 2]) / 4.0
        ux = 0.22 * sl + r.gauss(0, 0.10); uy = 1.0
        nn_ = math.hypot(ux, uy); ux /= nn_; uy /= nn_
        Ls = r.uniform(16, 44)
        cv.line([(x, y), (x + ux * Ls, y + uy * Ls)], (26, 46, 50, r.randint(18, 40)), r.uniform(1.5, 2.4))
    # 岩层线
    for _ in range(nstrata):
        j = r.randint(4, n - 90)
        hgt = base - top[j]
        if hgt < 40:
            continue
        d = r.uniform(16, 0.50 * hgt)
        Ls = r.randint(28, 80)
        pts = [(float(xs[k]), float(top[k]) + d) for k in range(j, min(j + Ls, n), 6)]
        if len(pts) > 3:
            cv.line(pts, (40, 58, 54, r.randint(16, 36)), 1.7)
    # 点苔
    for _ in range(ndot):
        j = r.randint(2, n - 3)
        x = float(xs[j]); y = float(top[j] + r.uniform(-2, 7))
        rad = r.uniform(1.4, 3.4)
        cv.ell(x, y, rad, rad, (36, 56, 38, r.randint(150, 215)))
    for _ in range(ndot // 2):
        j = r.randint(2, n - 3)
        hgt = base - top[j]
        if hgt < 60:
            continue
        x = float(xs[j]); y = float(top[j] + r.uniform(0.1, 0.45) * hgt)
        rad = r.uniform(1.2, 3.0)
        cv.ell(x, y, rad, rad, (40, 60, 40, r.randint(110, 180)))
    # 松
    for _ in range(npine):
        j = r.randint(2, n - 3)
        hgt = base - top[j]
        if hgt < 40:
            continue
        d = r.uniform(0.015, 0.38) * hgt
        y = float(top[j] + d)
        if y > base - 14:
            continue
        ph = r.uniform(15, 30) * pine_scale * (1.0 - 0.20 * d / max(1.0, hgt))
        pine(cv, float(xs[j]) + r.uniform(-7, 7), y, ph, r, r.randint(0, 2), 205)
    cv.stamp(img)

def auto_peaks(x0, x1, hmin, hmax, wmin, wmax, step, seed):
    rg = np.random.default_rng(seed)
    pk = []
    x = x0 + step * 0.5
    while x < x1:
        pk.append((x, rg.uniform(wmin, wmax), rg.uniform(wmin, wmax), rg.uniform(hmin, hmax), rg.uniform(1.45, 1.95)))
        x += step * rg.uniform(0.45, 0.95)
    return pk

# ---- 远山（两重）----
xs, top, _ = massif(0, W, 745, auto_peaks(0, W, 90, 210, 140, 240, 260, 31), 3, 0.16, 0.06)
paint_range(img, xs, top, 745, 520, CM_FAR2, alpha0=0.46, fade_frac=0.55, seed=101)
detail_mountain(img, xs, top, 745, random.Random(21), ink_alpha=54, nstroke=0, nstrata=0,
                npine=0, ndot=0, ink=(92, 112, 104), halo=False)

xs, top, _ = massif(0, W, 808, auto_peaks(0, W, 150, 300, 140, 250, 270, 47), 5, 0.17, 0.055)
paint_range(img, xs, top, 808, 540, CM_FAR, alpha0=0.58, fade_frac=0.52, seed=102)
detail_mountain(img, xs, top, 808, random.Random(22), ink_alpha=76, nstroke=120, nstrata=24,
                npine=10, ndot=30, ink=(70, 90, 86), pine_scale=0.65, halo=False)


TAPER = {63: (150, 300), 64: (300, 300), 66: (300, 300), 65: (300, 120)}
MAIN = [
    # x0, x1, base, ymin, seed, peaks
    (40, 1240, 960, 415, 63,
     [(520, 300, 330, 540, 1.15), (760, 240, 250, 400, 1.20), (300, 220, 230, 330, 1.25),
      (980, 200, 220, 290, 1.20), (640, 90, 80, 470, 1.15), (200, 120, 120, 240, 1.25),
      (860, 90, 80, 340, 1.20), (1120, 170, 190, 235, 1.20)]),
    (1250, 2120, 950, 520, 64,
     [(1500, 240, 250, 380, 1.20), (1760, 270, 290, 420, 1.15), (2000, 220, 240, 330, 1.20),
      (1380, 100, 90, 290, 1.20), (1880, 80, 80, 350, 1.20), (1620, 100, 90, 330, 1.20)]),
    (2440, 3060, 950, 540, 66,
     [(2620, 240, 260, 380, 1.20), (2860, 220, 240, 330, 1.20), (2520, 100, 90, 270, 1.20),
      (2750, 90, 80, 330, 1.20)]),
    (3050, 4096, 955, 420, 65,
     [(3560, 290, 330, 535, 1.15), (3300, 220, 240, 370, 1.20), (3820, 250, 270, 400, 1.20),
      (4010, 180, 200, 270, 1.20), (3680, 85, 80, 460, 1.15), (3400, 100, 90, 320, 1.20),
      (3950, 100, 95, 300, 1.20)]),
]
for (x0, x1, base, ymin, sd, pks) in MAIN:
    xs, top, _ = massif(x0, x1, base, pks, sd, 0.105, 0.045, taper=TAPER[sd])
    paint_range(img, xs, top, base, ymin, CM_MAIN, alpha0=0.975, fade_frac=0.30, seed=200 + sd)
    detail_mountain(img, xs, top, base, random.Random(sd * 7), ink_alpha=205, nstroke=760,
                    nstrata=110, npine=62, ndot=150, ink=(36, 38, 34), pine_scale=0.95)

# 中层淡雾
def mist_band(img, y0, y1, strength, seed, soft=55, col=(251, 243, 226)):
    rg = np.random.default_rng(seed)
    h = y1 - y0
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]
    xn = noise1(W, 9, rg)[None, :] * (soft * 0.55)
    prof = smoothstep(y0 + xn, y0 + xn + soft, ys) * (1 - smoothstep(y1 - soft + xn * 0.4, y1 + xn * 0.4, ys))
    nn = noise2(h, W, 5, 13, rg)
    patch = np.clip(0.52 + 0.58 * nn, 0.18, 1.0)
    fine = np.clip(0.80 + 0.22 * noise2(h, W, max(3, h // 9), 80, rg), 0.4, 1.1)
    a = np.clip(strength * prof * patch * fine, 0, 0.95)[..., None]
    sub = img[y0:y1]
    img[y0:y1] = sub * (1 - a) + np.array(col, np.float32) * a

mist_band(img, 770, 880, 0.15, 301, soft=60)

# 谷口低鞍（留出桥与雾的缺口，桥在其上跨越）
xs, top, _ = massif(2080, 2500, 948, [(2160, 200, 200, 62, 1.1), (2330, 190, 200, 95, 1.15)], 77, 0.10, 0.05, taper=200)
paint_range(img, xs, top, 948, 760, CM_MAIN, alpha0=0.95, fade_frac=0.5, seed=555)

print("main ranges done", round(time.time() - T0, 2))

# 山脚大雾
mist_band(img, 852, 966, 0.64, 302, soft=46)
mist_band(img, 946, 1012, 0.56, 303, soft=30, col=(252, 245, 230))

# 近岸坡（压在雾上、水线之前）
FORE = [
    (-40, 780, 1000, 81, [(140, 330, 340, 120, 1.00), (390, 260, 300, 175, 1.10), (600, 220, 230, 110, 1.05),
                          (740, 170, 190, 70, 1.05), (300, 90, 80, 150, 1.25)]),
    (3480, 4140, 1000, 83, [(3700, 270, 280, 175, 1.10), (3900, 280, 300, 130, 1.05), (4040, 190, 200, 95, 1.05),
                            (3800, 80, 75, 150, 1.25)]),
]
for (x0, x1, base, sd, pks) in FORE:
    xs, top, _ = massif(x0, x1, base, pks, sd, 0.12, 0.06, taper=150)
    paint_range(img, xs, top, base, 800, CM_NEAR, alpha0=0.975, fade_frac=0.10, seed=400 + sd)
    detail_mountain(img, xs, top, base, random.Random(sd * 13), ink_alpha=185, nstroke=420,
                    nstrata=48, npine=46, ndot=110, ink=(34, 30, 26), pine_scale=1.05)

print("fore done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 6. 水面
# ----------------------------------------------------------------------------
def paint_water(img, WL):
    h = H - WL
    tw = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    c0 = np.array([246, 223, 183], np.float32); c1 = np.array([234, 207, 162], np.float32)
    wat = c0[None, None, :] + (c1 - c0)[None, None, :] * tw[..., None]
    wat = wat + (noise2(h, W, 110, 14, rng) * 3.4 + noise2(h, W, 40, 60, rng) * 1.3)[..., None]
    img[WL:] = wat
paint_water(img, WL)

def reflect(img, WL, depth=300, alpha=0.34, smear=0.35, seed=5):
    rg = np.random.default_rng(seed)
    depth = min(depth, H - WL)
    src = img[WL - depth:WL][::-1].copy()
    pim = Image.fromarray(np.clip(src, 0, 255).astype(np.uint8))
    pim = pim.resize((max(8, W // 12), depth), Image.BILINEAR).resize((W, depth), Image.BICUBIC)
    sm = np.asarray(pim, dtype=np.float32)
    sm = src * (1 - smear) + sm * smear
    fade = (1 - np.linspace(0, 1, depth, dtype=np.float32)) ** 1.8
    rip = np.clip(0.70 + 0.45 * noise2(depth, W, depth // 7, 26, rg), 0.15, 1.5)
    a = (fade[:, None] * rip * alpha)[..., None]
    img[WL:WL + depth] = img[WL:WL + depth] * (1 - a) + sm * a
reflect(img, WL, 290, 0.40, 0.35, 51)

def sandbar(img, cx, cy, rx, ry, strength=0.45, seed=0):
    rg = np.random.default_rng(seed)
    x0 = max(0, int(cx - rx * 1.3)); x1 = min(W, int(cx + rx * 1.3))
    y0 = max(WL, int(cy - ry * 1.6)); y1 = min(H, int(cy + ry * 1.6))
    if x1 <= x0 or y1 <= y0: return
    ys = np.arange(y0, y1, dtype=np.float32)[:, None]; xs_ = np.arange(x0, x1, dtype=np.float32)[None, :]
    dd = ((xs_ - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2
    a = np.clip(strength * (1 - dd * 1.05) + 0.20 * noise2(y1 - y0, x1 - x0, 4, 10, rg), 0, 1) * smoothstep(0.0, 0.45, 1 - dd)
    a = np.clip(a, 0, 0.8)[..., None]
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + np.array([238, 215, 170], np.float32) * a

sandbar(img, 420, 1330, 420, 60, 0.40, 71)
sandbar(img, 1450, 1395, 380, 42, 0.34, 72)
sandbar(img, 2750, 1380, 430, 46, 0.34, 73)
sandbar(img, 3720, 1395, 380, 50, 0.38, 74)

print("water done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 7. 水纹
# ----------------------------------------------------------------------------
def water_lines(img, WL, n=3200, seed=3):
    rr = random.Random(seed)
    cv = Canvas((0, WL, W, H), ss=1)
    for _ in range(n):
        y = WL + 12 + (H - WL - 16) * (rr.random() ** 0.85)
        depth = (y - WL) / (H - WL)
        L = (26 + 150 * depth) * rr.uniform(0.5, 1.5)
        x = rr.uniform(-60, W - 10)
        ph = rr.uniform(0, 6.3); amp = 1.2 + 2.6 * depth
        pts = [(x + t * L, y + amp * math.sin(t * 3.4 + ph) * (0.4 + 0.6 * t)) for t in np.linspace(0, 1, 9)]
        if rr.random() < 0.55:
            col = (253, 246, 228, rr.randint(26, 86))
        else:
            col = (168, 138, 94, rr.randint(20, 52))
        cv.line(pts, col, rr.uniform(1.3, 2.6))
    for _ in range(64):
        cx = rr.uniform(60, W - 60); cy = WL + 40 + (H - WL - 60) * rr.random()
        sc = rr.uniform(0.5, 1.25) * (0.6 + 0.7 * (cy - WL) / (H - WL))
        ang0 = rr.uniform(0, 6.3)
        sp = [(cx + 18 * sc * (1 - t / (2 * math.pi * 1.75)) * math.cos(t + ang0),
               cy + 18 * sc * (1 - t / (2 * math.pi * 1.75)) * math.sin(t + ang0) * 0.55)
              for t in np.linspace(0, 2 * math.pi * 1.5, 40)]
        tail = [(cx + 18 * sc + t * 42 * sc, cy + 2.2 * math.sin(t * 3.0)) for t in np.linspace(0, 1.4, 14)]
        col = (150, 122, 84, rr.randint(40, 76))
        cv.line(sp, col, 1.8); cv.line(tail, col[:3] + (rr.randint(24, 50),), 1.6)
    cv.stamp(img)
water_lines(img, WL)

print("ripples done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 8. 石洲
# ----------------------------------------------------------------------------
ISLET_CM = [(0.00, (36, 52, 44)), (0.30, (54, 70, 52)), (0.55, (74, 82, 56)),
            (0.75, (108, 96, 64)), (0.90, (136, 116, 80)), (1.00, (156, 134, 96))]

def islet(img, x0, x1, ybase, sd, peaks, npine=3, ph=(46, 78)):
    xs, top, _ = massif(x0, x1, ybase, peaks, sd, 0.20, 0.09)
    ymin = float(top.min())
    paint_range(img, xs, top, ybase, ymin, ISLET_CM, alpha0=0.985, fade_frac=0.10, seed=sd + 5)
    rr = random.Random(sd * 3 + 1)
    detail_mountain(img, xs, top, ybase, rr, ink_alpha=205, nstroke=140, nstrata=12,
                    npine=0, ndot=52, ink=(26, 24, 22), pine_scale=0.9, halo=False)
    cv = Canvas((x0 - 40, int(ymin) - 110, x1 + 40, ybase + 4), ss=2)
    for _ in range(npine):
        j = rr.randint(4, len(xs) - 5)
        if ybase - top[j] < 18:
            continue
        y = float(top[j] + rr.uniform(0, 6))
        pine(cv, float(xs[j]) + rr.uniform(-6, 6), y, rr.uniform(*ph), rr, rr.randint(0, 2), 225)
    cv.stamp(img)
    return xs, top

islet(img, 960, 1300, 1188, 81, [(1040, 120, 130, 62, 1.5), (1120, 90, 100, 86, 1.7), (1210, 110, 120, 52, 1.5)], npine=4)
islet(img, 2270, 2680, 1320, 82, [(2360, 130, 140, 78, 1.6), (2460, 100, 110, 104, 1.7), (2560, 120, 130, 66, 1.5), (2630, 80, 90, 44, 1.5)], npine=4, ph=(54, 94))
islet(img, 3170, 3550, 1132, 83, [(3250, 120, 130, 58, 1.5), (3340, 96, 106, 84, 1.7), (3440, 120, 130, 56, 1.5)], npine=4)
for (bx, by, w_, h_, sd) in [(1560, 1310, 90, 30, 84), (2830, 1200, 76, 26, 85), (760, 1130, 70, 24, 86),
                             (3820, 1268, 84, 30, 87), (2020, 1110, 60, 20, 88), (330, 1120, 56, 18, 89)]:
    islet(img, bx - w_, bx + w_, by, sd, [(bx, w_ * 1.1, w_ * 1.1, h_, 1.6)], npine=1, ph=(34, 52))

print("islets done", round(time.time() - T0, 2))

def dark_reflect(img, x0, x1, ybase, depth, strength=0.34, seed=0):
    rg = np.random.default_rng(seed)
    x0 = max(0, x0); x1 = min(W, x1); depth = min(depth, H - ybase)
    if depth <= 0: return
    src = img[ybase - depth:ybase, x0:x1][::-1]
    pim = Image.fromarray(np.clip(src, 0, 255).astype(np.uint8)).resize((max(8, (x1 - x0) // 10), depth), Image.BILINEAR)
    pim = pim.resize((x1 - x0, depth), Image.BICUBIC)
    sm = np.asarray(pim, dtype=np.float32)
    sm = sm * 0.55 + np.asarray([210, 196, 160], np.float32) * 0.45
    fade = (1 - np.linspace(0, 1, depth, dtype=np.float32)) ** 1.6
    a = (fade[:, None] * strength * np.clip(0.75 + 0.4 * noise2(depth, x1 - x0, depth // 6, 20, rg), 0.1, 1.4))[..., None]
    img[ybase:ybase + depth, x0:x1] = img[ybase:ybase + depth, x0:x1] * (1 - a) + sm * a

dark_reflect(img, 940, 1320, 1188, 110, 0.46, 91)
dark_reflect(img, 2250, 2700, 1320, 110, 0.48, 92)
dark_reflect(img, 3150, 3570, 1132, 100, 0.44, 93)
dark_reflect(img, 1500, 1620, 1310, 50, 0.38, 94)
dark_reflect(img, 2770, 2900, 1200, 44, 0.38, 95)

# ----------------------------------------------------------------------------
# 9. 渔舟
# ----------------------------------------------------------------------------
def draw_boat(img):
    bx, by = 560, 1216
    cv = Canvas((bx - 260, by - 130, bx + 300, by + 90), ss=2)
    hull = (60, 50, 42); rim = (132, 108, 76); plank = (96, 78, 58)
    top = [(-180, -16), (-120, -6), (-30, 0), (60, -2), (140, -12), (176, -22)]
    bot = [(160, 4), (120, 16), (40, 22), (-50, 22), (-120, 14), (-160, 0)]
    cv.poly([(bx + p[0], by + p[1]) for p in top + bot], hull)
    cv.line([(bx + p[0], by + p[1]) for p in top], rim, 4.0)
    cv.line([(bx - 170, by - 2), (bx + 168, by - 6)], plank, 1.8)
    arc_pts = [(bx - 34 + 62 * math.cos(t), by - 6 - 34 * math.sin(t)) for t in np.linspace(0, math.pi, 26)]
    cv.poly(arc_pts + [(bx + 28, by - 6), (bx - 34, by - 6)], (66, 58, 50))
    for k in range(-3, 4):
        xx_ = bx - 34 + 10 * (k + 3)
        cv.line([(xx_, by - 6), (xx_ + 4 * (k * 0.2), by - 38)], (40, 36, 32, 200), 1.6)
    cv.line(arc_pts, (106, 92, 70), 3.0)
    fxp = bx + 104
    cv.line([(fxp, by - 2), (fxp, by - 40)], (74, 60, 46), 12)
    cv.line([(fxp, by - 18), (fxp - 26, by - 4)], (74, 60, 46), 5)
    cv.line([(fxp, by - 18), (fxp + 22, by - 2)], (74, 60, 46), 5)
    cv.ell(fxp, by - 46, 8, 9, (214, 180, 138))
    cv.poly([(fxp - 19, by - 52), (fxp, by - 64), (fxp + 19, by - 52), (fxp + 12, by - 49),
             (fxp - 12, by - 49)], (196, 168, 112))
    cv.line([(fxp - 19, by - 52), (fxp + 19, by - 52)], (110, 88, 54), 2.0)
    cv.line([(fxp - 6, by - 34), (fxp + 96, by + 18)], (86, 72, 54), 4.0)
    cv.line([(fxp - 6, by - 34), (fxp + 30, by - 8)], (120, 104, 76), 2.0)
    cv.ell(fxp - 8, by - 32, 6, 5, (214, 180, 138))
    cv.stamp(img)
draw_boat(img)
dark_reflect(img, 380, 790, 1240, 90, 0.40, 96)

def boat_ripples(img):
    rr = random.Random(97)
    cv = Canvas((300, 1180, 900, 1360), ss=1)
    for i in range(30):
        y = 1232 + i * 2.0 + rr.uniform(-2, 2)
        x0 = 380 - i * 2.4; x1 = 760 + i * 2.4
        cv.line([(x0 + 20, y), ((x0 + x1) / 2, y + 2), (x1 - 20, y)], (253, 246, 228, max(10, 50 - i)), 1.8)
    cv.stamp(img)
boat_ripples(img)

print("boat done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 10. 红梅 / 红叶树 / 近松
# ----------------------------------------------------------------------------
def plum(img):
    rr = random.Random(131)
    cv = Canvas((0, 30, 780, 460), ss=2)
    ink = (52, 42, 36)
    main = [(0, 250), (70, 226), (150, 210), (235, 200), (320, 172), (420, 138), (500, 118),
            (570, 96), (625, 70), (660, 50)]
    for i in range(len(main) - 1):
        cv.line([main[i], main[i + 1]], ink + (235,), 15 - i * 1.3)
    br = [(320, 172, 400, 232, 470, 246), (420, 138, 445, 70, 470, 34), (500, 118, 560, 180, 640, 200),
          (235, 200, 250, 262, 300, 300), (570, 96, 600, 40, 620, 12), (150, 210, 120, 268, 70, 300),
          (640, 200, 690, 240, 730, 246)]
    for (x0, y0, x1, y1, x2, y2) in br:
        cv.line([(x0, y0), (x1, y1), (x2, y2)], ink + (225,), rr.uniform(5, 8))
        cv.line([(x1, y1), (x1 + rr.uniform(-30, 30), y1 - rr.uniform(18, 44))], ink + (220,), 3)
    def blossom(px, py, s):
        for a in range(5):
            ang = a * 1.2566 + rr.uniform(-0.2, 0.2)
            cv.ell(px + s * 0.9 * math.cos(ang), py + s * 0.9 * math.sin(ang), s * 0.75, s * 0.62, (196, 66, 46, 220))
        cv.ell(px, py, s * 0.55, s * 0.55, (232, 150, 96, 230))
        cv.ell(px, py, s * 0.22, s * 0.22, (240, 206, 150, 240))
    spots = []
    for (x0, y0, x1, y1, x2, y2) in br:
        for t in np.linspace(0.15, 1, 6):
            spots.append((x0 + (x1 - x0) * t + (x2 - x1) * t * t, y0 + (y1 - y0) * t + (y2 - y1) * t * t))
    for i in range(28):
        t = rr.random(); j = rr.randint(0, len(main) - 2)
        spots.append((main[j][0] + (main[j + 1][0] - main[j][0]) * t + rr.uniform(-14, 14),
                      main[j][1] + (main[j + 1][1] - main[j][1]) * t + rr.uniform(-16, 16)))
    for (sx_, sy_) in spots:
        if rr.random() < 0.8:
            blossom(sx_, sy_, rr.uniform(4.5, 9.0))
    cv.stamp(img)
plum(img)

def red_tree(cv, x, y, h, rr):
    cv.line([(x, y), (x + rr.uniform(-3, 3), y - h * 0.55), (x + rr.uniform(-9, 9), y - h * 0.86)],
            (62, 48, 38, 232), max(1.6, h * 0.055))
    for i in range(12):
        px = x + rr.uniform(-0.45, 0.45) * h
        py = y - h * rr.uniform(0.42, 1.02)
        rad = h * rr.uniform(0.05, 0.12)
        col = [(198, 74, 48), (216, 100, 58), (172, 54, 44), (228, 128, 70)][rr.randint(0, 3)]
        cv.ell(px, py, rad * 1.5, rad, col + (205,))
    for i in range(9):
        px = x + rr.uniform(-0.42, 0.42) * h
        py = y - h * rr.uniform(0.45, 1.0)
        cv.line([(px, py), (px + rr.uniform(-4, 4), py + rr.uniform(-6, 6))], (60, 46, 36, 200), 1.4)

cv = Canvas((3520, 780, 4096, 1020), ss=2)
rr = random.Random(141)
for (tx, ty, th) in [(3760, 900, 78), (3920, 880, 64), (3630, 930, 58)]:
    red_tree(cv, tx, ty, th, rr)
cv.stamp(img)
cv = Canvas((860, 1080, 1340, 1200), ss=2)
rr = random.Random(142)
for (tx, ty, th) in [(1215, 1172, 56), (1010, 1180, 48)]:
    red_tree(cv, tx, ty, th, rr)
cv.stamp(img)
cv = Canvas((2240, 1210, 2720, 1335), ss=2)
rr = random.Random(143)
red_tree(cv, 2605, 1310, 54, rr)
cv.stamp(img)

cv = Canvas((0, 780, 720, 1010), ss=2)
rr = random.Random(151)
for (tx, ty, th) in [(160, 905, 84), (300, 880, 70), (430, 918, 60), (90, 940, 52)]:
    pine(cv, tx, ty, th, rr, 0, 230)
cv.stamp(img)
cv = Canvas((3520, 800, 4096, 1015), ss=2)
rr = random.Random(152)
for (tx, ty, th) in [(3700, 895, 80), (3840, 870, 68), (4000, 900, 74), (3580, 930, 50)]:
    pine(cv, tx, ty, th, rr, 0, 230)
cv.stamp(img)

print("trees done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 11. 亭台 / 拱桥 / 瀑布
# ----------------------------------------------------------------------------
def roof(cv, cx, y, w, h, col, upt=0.34, ink=(36, 40, 38)):
    r_ = [(cx - w / 2, y - h * upt), (cx - w * 0.30, y - h * 0.62), (cx - w * 0.10, y - h * 0.92),
          (cx, y - h), (cx + w * 0.10, y - h * 0.92), (cx + w * 0.30, y - h * 0.62),
          (cx + w / 2, y - h * upt), (cx + w * 0.34, y - h * 0.16), (cx, y - h * 0.06),
          (cx - w * 0.34, y - h * 0.16)]
    cv.poly(r_, col)
    cv.line([(cx - w / 2, y - h * upt), (cx - w * 0.30, y - h * 0.62), (cx, y - h), (cx + w * 0.30, y - h * 0.62),
             (cx + w / 2, y - h * upt)], ink + (210,), 2.2)
    cv.line([(cx - w / 2, y - h * upt), (cx - w * 0.34, y - h * 0.16), (cx, y - h * 0.06),
             (cx + w * 0.34, y - h * 0.16), (cx + w / 2, y - h * upt)], ink + (170,), 1.8)

def pavilion(cv, px, py, s=1.0):
    red = (168, 62, 46); stone = (222, 212, 186); tile = (74, 112, 112); tile2 = (58, 92, 96)
    ink = (36, 34, 30)
    cv.poly([(px - 64 * s, py), (px + 64 * s, py), (px + 58 * s, py + 12 * s), (px - 58 * s, py + 12 * s)], stone)
    cv.line([(px - 64 * s, py), (px + 64 * s, py)], ink + (190,), 2.0)
    for dx_ in (-48, -16, 16, 48):
        cv.line([(px + dx_ * s, py), (px + dx_ * s, py - 44 * s)], red + (240,), 5.5 * s)
    cv.line([(px - 52 * s, py - 12 * s), (px + 52 * s, py - 12 * s)], (120, 60, 46, 200), 2.4)
    roof(cv, px, py - 44 * s, 136 * s, 30 * s, tile + (245,))
    for dx_ in (-30, -10, 10, 30):
        cv.line([(px + dx_ * s, py - 68 * s), (px + dx_ * s, py - 92 * s)], red + (240,), 4.0 * s)
    cv.line([(px - 34 * s, py - 74 * s), (px + 34 * s, py - 74 * s)], (120, 60, 46, 200), 2.0)
    roof(cv, px, py - 90 * s, 96 * s, 26 * s, tile2 + (245,))
    cv.line([(px, py - 114 * s), (px, py - 128 * s)], ink + (220,), 2.6)

def waterfall(cv, x, ytop, ybot, w=9, seed=0):
    rr = random.Random(seed)
    ph = rr.uniform(0, 3); ph2 = rr.uniform(0, 6)
    Hh = ybot - ytop
    pts = [(x + 6 * math.sin(t * 5.0 + ph) * (0.25 + t) + 2.5 * math.sin(t * 13 + ph2), ytop + Hh * t)
           for t in np.linspace(0, 1, 28)]
    cv.line(pts, (244, 247, 240, 118), w * 0.72)
    cv.line(pts, (255, 255, 252, 118), max(2.0, w * 0.30))
    for k in range(6):
        dx = rr.uniform(-1.5, 1.5) * w
        cv.line([(x + dx * 0.3, ybot - 8), (x + dx * 1.7, ybot + rr.uniform(4, 20))],
                (250, 251, 246, rr.randint(46, 84)), 1.9)
    cv.ell(x, ybot + 8, w * 2.6, w * 1.1, (250, 250, 244, 105))
    cv.ell(x, ybot + 15, w * 4.2, w * 1.9, (250, 250, 246, 55))
    cv.line([(x - w * 1.1, ytop - 3), (x - w * 1.6, ytop + 26)], (44, 46, 40, 185), 2.4)
    cv.line([(x + w * 1.1, ytop - 3), (x + w * 1.6, ytop + 26)], (44, 46, 40, 185), 2.4)

def bridge(img, x0, x1, ydeck, ybase, seed=0):
    cv = Canvas((x0 - 30, ydeck - 80, x1 + 30, ybase + 24), ss=2)
    stone = (222, 214, 192); stone2 = (198, 188, 164); ink = (92, 86, 72); white = (243, 237, 220)
    n = 44
    deck = [(x0 + (x1 - x0) * t, ydeck - 22 * math.sin(math.pi * t)) for t in np.linspace(0, 1, n)]
    for i in range(n - 1):
        cv.line([deck[i], deck[i + 1]], stone2 + (245,), 16)
    for i in range(n - 1):
        cv.line([(deck[i][0], deck[i][1] - 4), (deck[i + 1][0], deck[i + 1][1] - 4)], stone + (240,), 8)
    rail = [(p[0], p[1] - 16) for p in deck]
    cv.line(rail, white + (235,), 3.2)
    cv.line([(p[0], p[1] - 6) for p in deck], white + (200,), 2.0)
    for i in range(0, n, 2):
        cv.line([(rail[i][0], rail[i][1] - 6), (rail[i][0], deck[i][1] - 2)], white + (235,), 2.4)
    piers = [x0, x0 + (x1 - x0) * 0.30, x0 + (x1 - x0) * 0.62, x1]
    for px in piers:
        cv.line([(px, ydeck - 22 * math.sin(math.pi * (px - x0) / (x1 - x0)) + 4), (px, ybase)], stone2 + (245,), 14)
        cv.line([(px - 7, ybase), (px + 7, ybase)], ink + (150,), 3)
    arcs = [(x0 + (x1 - x0) * 0.15, (x1 - x0) * 0.13), (x0 + (x1 - x0) * 0.46, (x1 - x0) * 0.15),
            (x0 + (x1 - x0) * 0.81, (x1 - x0) * 0.135)]
    for (cx, rad) in arcs:
        cy = ybase - 4
        cv.arc(cx, cy, rad, rad * 0.94, 180, 360, stone + (248,), 9)
        cv.arc(cx, cy, rad + 7, rad * 0.94 + 7, 180, 360, ink + (80,), 1.8)
    cv.stamp(img)
    # 水中倒影
    c2 = Canvas((x0 - 30, ybase - 2, x1 + 30, ybase + 70), ss=1)
    for i in range(0, n - 1, 2):
        c2.line([(deck[i][0], ybase + 3), (deck[i][0], ybase + 3 + (ybase - deck[i][1]) * 0.5)],
                stone2 + (90,), 7)
    for px in piers:
        c2.line([(px, ybase + 2), (px, ybase + 44)], stone2 + (95,), 13)
    for (cx, rad) in arcs:
        c2.arc(cx, ybase + 2, rad, rad * 0.75, 0, 180, stone + (70,), 8)
    c2.stamp(img, blur=3)

cv = Canvas((1020, 690, 1240, 830), ss=2)
pavilion(cv, 1128, 792, 0.86)
cv.stamp(img)
cv = Canvas((2760, 640, 2940, 780), ss=2)
pavilion(cv, 2842, 742, 0.70)
cv.stamp(img)

cv = Canvas((1750, 560, 1990, 830), ss=2)
waterfall(cv, 1860, 610, 800, 10, 3)
cv.stamp(img)
cv = Canvas((3460, 540, 3700, 800), ss=2)
waterfall(cv, 3572, 590, 775, 10, 4)
cv.stamp(img)

bridge(img, 2130, 2470, 898, 958, 5)

print("architecture done", round(time.time() - T0, 2))

# ----------------------------------------------------------------------------
# 12. 罩染收尾
# ----------------------------------------------------------------------------
mist_band(img, 600, 760, 0.09, 305, soft=70, col=(250, 240, 218))
mist_band(img, 1040, 1105, 0.14, 306, soft=28, col=(250, 242, 224))

img = img * 0.985 + np.array([246, 224, 188], np.float32) * 0.015
vx = (xx / W - 0.5) * 2; vy = (yy / H - 0.5) * 2
vig = 1 - 0.050 * (vx ** 2 * 0.55 + vy ** 2)
img *= vig[..., None]
img += rng.standard_normal((H, W), dtype=np.float32)[..., None] * 1.2

def seal(img, x, y, s, alpha=70):
    cv = Canvas((x - 6, y - 6, x + s + 6, y + s + 6), ss=2)
    c = (176, 62, 46, alpha)
    cv.line([(x, y), (x + s, y), (x + s, y + s), (x, y + s), (x, y)], c, 3.0)
    rr = random.Random(9)
    for i in range(4):
        yy_ = y + s * (0.2 + 0.2 * i)
        cv.line([(x + s * 0.16, yy_), (x + s * 0.84, yy_ + rr.uniform(-2, 2))], c, 2.4)
    for i in range(3):
        cv.line([(x + s * (0.3 + 0.2 * i), y + s * 0.12), (x + s * (0.3 + 0.2 * i), y + s * 0.88)], c, 2.0)
    cv.stamp(img)
seal(img, 3944, 58, 54, 62)
seal(img, 96, 1372, 46, 44)

out = np.clip(img, 0, 255).astype(np.uint8)
Image.fromarray(out).save(OUT, compress_level=1)
print("saved", OUT, round(time.time() - T0, 2), "s")
Image.fromarray(out).reduce(2).resize((1600, 1600 * H // W), Image.BILINEAR).save("/tmp/paint-agent/preview_v2.png", compress_level=1)
print("total", round(time.time() - T0, 2), "s")
