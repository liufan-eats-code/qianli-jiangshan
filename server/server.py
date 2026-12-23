#!/usr/bin/env python3
"""千里江山·新年题跋 — 服务端（零依赖，Python 3.10+ 标准库 + SQLite）。

模型：每人一卷。身份为匿名设备标识（前端生成 128 位随机 deviceId 存
localStorage，每次请求以 X-Device-Id 头发送；服务端只存其 SHA-256）。
换设备/清缓存即失去原卷——这是用户 2026-12-22 选定的 C 方案。

运行：  python3 server/server.py            # 默认 0.0.0.0:8787
环境变量：
  PORT              监听端口（默认 8787）
  QIANLI_DB         SQLite 路径（默认 server/qianli.db）
  QIANLI_SITE       前端目录（默认 ../site）
  DAILY_LIMIT       每访客每卷每日留言上限（默认 3，唱和计入）
  MODERATION_URL    外部内容审核接口（可选，POST {text} → {ok:bool}）
  MODERATION_KEY    审核接口 Bearer key（可选，只放服务端环境）
  BLOCK_WORDS_FILE  本地敏感词表（可选，一行一词）
未配置外部审核时使用本地词表 + 基础规则；正式上线务必接真实审核服务。
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
SITE = Path(os.environ.get("QIANLI_SITE", ROOT.parent / "site")).resolve()
DB_PATH = os.environ.get("QIANLI_DB", str(ROOT / "qianli.db"))
PORT = int(os.environ.get("PORT", "8787"))
HOST = os.environ.get("HOST", "0.0.0.0")
DAILY_LIMIT = int(os.environ.get("DAILY_LIMIT", "3"))
IP_SCROLL_DAILY_LIMIT = int(os.environ.get("IP_SCROLL_DAILY_LIMIT", "10"))
IP_DAILY_LIMIT = int(os.environ.get("IP_DAILY_LIMIT", "30"))
SCROLL_LETTER_CAP = int(os.environ.get("SCROLL_LETTER_CAP", "1440"))
# 春节显现切换：农历丁未年正月初一 00:00（北京时间 UTC+8）。
# 干支年号仅出现于此内部注释，不进任何界面文案；可用 SPRING_SWITCH_ISO 注入测试。
SPRING_SWITCH_MS = int(datetime.fromisoformat(
    os.environ.get("SPRING_SWITCH_ISO", "2027-02-06T00:00:00+08:00")).timestamp() * 1000)


def spring_revealed():
    return now_ms() >= SPRING_SWITCH_MS
ZERO_TS = datetime(2027, 1, 1, 0, 0, tzinfo=timezone(timedelta(hours=8))).timestamp()
TZ8 = timezone(timedelta(hours=8))

# 与前端 site/index.html 同步的锚点池（宽高百分比）与题跋格（世界坐标）。
# 前端改池子时必须同步这里；每段容量 = 锚点 56 + 题跋格 16 = 72，满段续纸。
W, H = 4096, 1462
POOL = {
    "boat": [[41.6,63.4],[50.6,63.0],[51.4,69.6],[45.0,73.8],[57.4,72.2],[60.6,65.6],[70.2,84.0],[77.2,86.2],[85.0,85.6],[95.6,85.4],[22.2,87.4],[35.2,72.6]],
    "tree": [[36.0,64.2],[46.2,80.0],[53.8,81.4],[62.6,80.4],[37.2,86.4],[43.8,87.6],[50.8,80.9],[57.6,83.6],[66.0,82.0],[6.8,48.4],[7.0,73.4],[5.2,74.6],[83.8,66.2],[90.6,66.4],[93.8,66.8],[97.0,66.8],[88.6,80.0],[91.8,81.4],[95.2,80.0],[95.8,82.6]],
    "pav": [[37.8,62.2],[58.6,78.0],[52.4,61.6],[48.6,79.6],[85.8,64.2],[92.2,63.8]],
    "stele": [[39.6,65.6],[48.0,82.0],[55.6,83.4],[60.8,83.8],[41.8,86.6],[34.8,84.2],[44.8,86.6],[66.6,84.0],[85.2,67.2],[91.0,67.4],[95.2,67.4],[84.2,82.8],[88.4,83.0],[91.8,84.2],[94.6,80.6],[8.8,76.2],[72.0,85.0],[33.2,86.4]],
}
SLOTS = [[1687,769],[1991,768],[2179,945],[2552,950],[1667,1073],[164,1319],[332,1319],[500,1319],[668,1319],[836,1319],[2007,1298],[2146,1298],[2318,1298],[3056,1298],[3228,1298],[3400,1298]]
# ---- 意象落点分区（与前端 site/index.html 的 ZONE 常量逐项一致；tests/test_api.py 校验）----
# 坐标单位：整图百分比 [x0, x1, y0, y1]；W, H 为原图段像素。
ZONE = {
    "W": 4096, "H": 1462,
    "FORBID": [                       # 不可落位：红日 / 雁阵 / 白鹿 / 题款右下 / 题款左上
        [58.8, 65.5, 20.5, 35.5],
        [40.2, 54.2, 25.2, 35.2],
        [74.2, 79.2, 26.8, 33.4],
        [96.1, 99.5, 77.3, 94.1],
        [0.0, 8.0, 0.0, 18.0],
    ],
    "FIXED": [                        # 原图固定物，新元素不得压住
        [20, 27, 38, 68], [60, 74, 58, 73], [67, 73, 72, 85],
        [82, 87, 77, 92], [43, 49, 74, 80], [7, 30, 54, 78],
    ],
    "LAND": [[0, 45, 66, 95], [44, 95, 70, 95]],
    "WATER": [[28, 60, 60, 84]],
    "SKY_Y": 25,
    "BASE_W": {"boat": 180, "tree": 150, "pav": 220, "stele": 80, "rock": 160, "plum": 200},
    "SPRITE_META": {
        "boat-01": "boat", "boat-02": "boat", "boat-03": "boat",
        "tree-01": "tree", "tree-02": "tree", "tree-03": "tree",
        "pavilion-01": "pav", "pavilion-02": "pav", "pavilion-03": "pav",
        "stele-01": "stele", "stele-02": "stele", "stele-03": "stele",
        "rock-01": "rock", "rock-02": "rock", "rock-03": "rock",
        "plum-01": "plum", "plum-02": "plum", "plum-03": "plum",
    },
}
FORBID = ZONE["FORBID"]
FORBID_TOL = 0.6                      # 百分比容差，与前端一致
SCALE_MIN, SCALE_MAX = 0.6, 1.6


def clamp_scale(v, default=1.0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return max(SCALE_MIN, min(SCALE_MAX, v))


def depth_of(v):
    """远景略小：v 为整图纵向比例。"""
    return 0.75 + 0.25 * max(0.0, min(1.0, (v - 0.55) / 0.40))


def _px_rect(r, expand=0.0):
    x0, x1, y0, y1 = r
    return (x0 / 100 * W - expand * W / 100, x1 / 100 * W + expand * W / 100,
            y0 / 100 * H - expand * H / 100, y1 / 100 * H + expand * H / 100)


FORBID_PX = [_px_rect(r, FORBID_TOL) for r in ZONE["FORBID"]]
FIXED_PX = [_px_rect(r) for r in ZONE["FIXED"]]
LAND_PX = [_px_rect(r) for r in ZONE["LAND"]]
WATER_PX = [_px_rect(r) for r in ZONE["WATER"]]


def _intersects(a, b):
    return a[0] <= b[1] and a[1] >= b[0] and a[2] <= b[3] and a[3] >= b[2]


def _gap(a, b):
    dx = max(b[0] - a[1], a[0] - b[1], 0.0)
    dy = max(b[2] - a[3], a[2] - b[3], 0.0)
    return (dx * dx + dy * dy) ** 0.5


def letter_type(row):
    if row["sprite_id"]:
        return ZONE["SPRITE_META"].get(row["sprite_id"], row["elem_type"] or "tree")
    return row["elem_type"] or "tree"


def footprint(elem_type, scale, x, y):
    """底部中心为基座的渲染 AABB（像素）：[x0, x1, y0, y1]；占位宽高比 1:1。"""
    w = ZONE["BASE_W"].get(elem_type, 80) * clamp_scale(scale) * depth_of(y / H)
    return (x - w / 2, x + w / 2, y - w, y)


def landing_ok(elem_type, seg, x, y, scale=1.0, others=()):
    """统一落点判定。返回 (ok, reason)，reason ∈ ok/bounds/sky/forbidden/fixed/region/overlap。
    others: 同段其他可见意象 (elem_type, scale, x, y)。"""
    if elem_type not in ZONE["BASE_W"]:
        return False, "region"
    a = footprint(elem_type, scale, x, y)
    if a[0] < 0 or a[1] > W or a[2] < 0 or a[3] > H:
        return False, "bounds"
    if a[2] < ZONE["SKY_Y"] / 100 * H:
        return False, "sky"
    if seg == 0:
        if any(_intersects(a, z) for z in FORBID_PX):
            return False, "forbidden"
        if any(_intersects(a, z) for z in FIXED_PX):
            return False, "fixed"
    zones = WATER_PX if elem_type == "boat" else LAND_PX
    if not any(a[0] >= z[0] and a[1] <= z[1] and a[2] >= z[2] and a[3] <= z[3] for z in zones):
        return False, "region"
    half = (a[1] - a[0]) / 2
    for (t2, s2, x2, y2) in others:
        if _gap(a, footprint(t2, s2, x2, y2)) < half:
            return False, "overlap"
    return True, "ok"


def _others_for(scroll_id, seg, exclude_id=None):
    rows = _db.execute(
        "SELECT id, elem_type, sprite_id, scale, pos_x, pos_y FROM letters "
        "WHERE scroll_id=? AND status='approved' AND hidden=0 AND segment_idx=? "
        "AND kind!='text'", (scroll_id, seg)).fetchall()
    return [(letter_type(r), r["scale"] or 1.0, r["pos_x"], r["pos_y"])
            for r in rows if r["id"] != exclude_id]


def default_pos(scroll_id, letter_id, elem_type, scale=1.0):
    """确定性默认位（不依赖加载顺序）：从固定候选网格按 id 哈希起点顺延，
    取第一个通过全部落点规则的格子；全被占时退回第一个候选。"""
    if elem_type == "boat":
        xs, ys = range(32, 59, 3), (70, 74, 78, 82)
    else:
        xs, ys = (6, 12, 18, 24, 32, 38, 42, 48, 54, 60, 66, 72, 78, 84, 90), (82, 86, 90, 94)
    cand = [(x / 100 * W, y / 100 * H) for y in ys for x in xs]
    start = fnv1a(letter_id) % len(cand)
    others = _others_for(scroll_id, 0, exclude_id=letter_id)
    for i in range(len(cand)):
        x, y = cand[(start + i) % len(cand)]
        if landing_ok(elem_type, 0, x, y, scale, others)[0]:
            return x, y, 0
    x, y = cand[start]
    return x, y, 0

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id TEXT PRIMARY KEY, device_hash TEXT UNIQUE NOT NULL,
  nickname TEXT DEFAULT '', created_at INTEGER NOT NULL, last_seen_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS scrolls(
  id TEXT PRIMARY KEY, owner_id TEXT UNIQUE NOT NULL REFERENCES users(id),
  title TEXT DEFAULT '', guestbook_open INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'active', version INTEGER NOT NULL DEFAULT 1,
  created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS letters(
  id TEXT PRIMARY KEY, scroll_id TEXT NOT NULL REFERENCES scrolls(id),
  author_id TEXT NOT NULL REFERENCES users(id),
  text TEXT NOT NULL, seal TEXT DEFAULT '福', ink TEXT DEFAULT 'dark',
  layout TEXT DEFAULT 'vertical', author_name TEXT DEFAULT '过客',
  custom_seal TEXT, chant_reply_to TEXT, chant_seq INTEGER,
  kind TEXT, elem_type TEXT, segment_idx INTEGER, anchor_idx INTEGER,
  pos_x REAL, pos_y REAL, pos_custom INTEGER NOT NULL DEFAULT 0,
  hidden INTEGER NOT NULL DEFAULT 0,
  sprite_id TEXT, scale REAL NOT NULL DEFAULT 1.0, rotation REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'approved', moderation TEXT,
  created_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS idx_letters_scroll ON letters(scroll_id, created_at);
CREATE TABLE IF NOT EXISTS praises(
  letter_id TEXT NOT NULL REFERENCES letters(id), user_id TEXT NOT NULL,
  created_at INTEGER NOT NULL, PRIMARY KEY(letter_id, user_id));
CREATE TABLE IF NOT EXISTS stamps(
  id TEXT PRIMARY KEY, scroll_id TEXT NOT NULL, user_id TEXT NOT NULL,
  seal TEXT DEFAULT '福', custom TEXT, x REAL, y REAL, rot REAL,
  created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS visits(
  scroll_id TEXT NOT NULL, user_id TEXT NOT NULL,
  first_seen_at INTEGER NOT NULL, last_seen_at INTEGER NOT NULL,
  visit_count INTEGER NOT NULL DEFAULT 1, saved_at INTEGER,
  zero_tide_played_at INTEGER, PRIMARY KEY(scroll_id, user_id));
CREATE TABLE IF NOT EXISTS scene_entities(
  scroll_id TEXT NOT NULL, entity_id TEXT NOT NULL,
  x REAL NOT NULL, y REAL NOT NULL, scale REAL NOT NULL DEFAULT 1.0,
  updated_at INTEGER NOT NULL, PRIMARY KEY(scroll_id, entity_id));
"""

_lock = threading.Lock()

def _migrate():
    cols = {r[1] for r in _db.execute("PRAGMA table_info(scrolls)")}
    for col in ("recovery_salt", "recovery_hash", "recovery_lookup"):
        if col not in cols:
            _db.execute(f"ALTER TABLE scrolls ADD COLUMN {col} TEXT")
    _db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_scrolls_recovery "
                "ON scrolls(recovery_lookup) WHERE recovery_lookup IS NOT NULL")
    _db.execute("CREATE TABLE IF NOT EXISTS rate_events("
                "kind TEXT NOT NULL, key_hash TEXT NOT NULL, created_at INTEGER NOT NULL)")
    _db.execute("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")
    _db.execute("CREATE TABLE IF NOT EXISTS scene_entities("
                "scroll_id TEXT NOT NULL, entity_id TEXT NOT NULL,"
                "x REAL NOT NULL, y REAL NOT NULL, scale REAL NOT NULL DEFAULT 1.0,"
                "updated_at INTEGER NOT NULL, PRIMARY KEY(scroll_id, entity_id))")
    lcols = {r[1] for r in _db.execute("PRAGMA table_info(letters)")}
    if "ip_hash" not in lcols:
        _db.execute("ALTER TABLE letters ADD COLUMN ip_hash TEXT")
    for col, decl in (("sprite_id", "TEXT"), ("scale", "REAL NOT NULL DEFAULT 1.0"),
                      ("rotation", "REAL NOT NULL DEFAULT 0")):
        if col not in lcols:
            _db.execute(f"ALTER TABLE letters ADD COLUMN {col} {decl}")
    _db.commit()

_db = sqlite3.connect(DB_PATH, check_same_thread=False)
_db.row_factory = sqlite3.Row
_db.executescript(SCHEMA)
_db.commit()
_migrate()


def _meta_salt():
    row = _db.execute("SELECT v FROM meta WHERE k='ip_salt'").fetchone()
    if row:
        return row[0]
    salt = secrets.token_hex(16)
    with _lock:
        _db.execute("INSERT OR IGNORE INTO meta(k,v) VALUES('ip_salt',?)", (salt,))
        _db.commit()
    return _db.execute("SELECT v FROM meta WHERE k='ip_salt'").fetchone()[0]


def hash_key(value):
    return hashlib.sha256((_meta_salt() + "|" + value).encode()).hexdigest()


def rate_limited(kind, keys, limit, window_ms):
    since = now_ms() - window_ms
    for k in keys:
        cnt = _db.execute(
            "SELECT COUNT(*) c FROM rate_events WHERE kind=? AND key_hash=? AND created_at>=?",
            (kind, k, since)).fetchone()["c"]
        if cnt >= limit:
            return True
    return False


def rate_record(kind, keys):
    with _lock:
        for k in keys:
            _db.execute("INSERT INTO rate_events(kind,key_hash,created_at) VALUES(?,?,?)",
                        (kind, k, now_ms()))
        _db.commit()


def now_ms():
    return int(time.time() * 1000)


def fnv1a(s):
    h = 2166136261
    for ch in s:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def type_of(letter_id):
    h = fnv1a(letter_id) % 100
    return "boat" if h < 19 else "tree" if h < 58 else "pav" if h < 68 else "stele"


def in_forbidden(seg, x, y):
    if seg != 0:
        return False
    px, py = x / W * 100, y / H * 100
    return any(x0 - 0.6 <= px <= x1 + 0.6 and y0 - 0.6 <= py <= y1 + 0.6
               for x0, x1, y0, y1 in FORBID)


ZONE_ERR = {
    "bounds": "意象超出卷面边缘",
    "sky": "天空是留白 · 不宜摆放",
    "forbidden": "此处是不可改动的画面 · 换个位置",
    "fixed": "此处已有原图之物 · 换个位置",
    "region": "舟须在水，树亭碑梅石须在岸",
    "overlap": "与旁边的意象太挤了 · 留些空白",
}


def assign_position(scroll_id, letter_id):
    """在本卷内按现有 approved 留言数派生默认位置（与前端旧确定性分配同构，
    但作用域只限本卷；卷主拖动后以 pos_custom 覆盖）。"""
    rows = _db.execute(
        "SELECT elem_type, kind, segment_idx FROM letters "
        "WHERE scroll_id=? AND status='approved' AND hidden=0", (scroll_id,)).fetchall()
    t = type_of(letter_id)
    seg = 0
    while True:
        used = sum(1 for r in rows if r["segment_idx"] == seg
                   and r["kind"] == "anchor" and r["elem_type"] == t)
        slots = sum(1 for r in rows if r["segment_idx"] == seg and r["kind"] == "text")
        if used < len(POOL[t]):
            a = POOL[t][used]
            return t, "anchor", seg, used, a[0] / 100 * W, a[1] / 100 * H
        if slots < len(SLOTS):
            s = SLOTS[slots]
            return t, "text", seg, slots, float(s[0]), float(s[1])
        seg += 1


# ---------------- 内容审核 ----------------
_block_words = None


def block_words():
    global _block_words
    if _block_words is None:
        _block_words = []
        p = os.environ.get("BLOCK_WORDS_FILE", str(ROOT / "block_words.txt"))
        if Path(p).exists():
            _block_words = [w.strip() for w in Path(p).read_text(encoding="utf-8").splitlines() if w.strip()]
    return _block_words


def moderate(text):
    """返回 (ok, detail)。外部审核优先；未配置时本地词表+基础规则。"""
    url = os.environ.get("MODERATION_URL")
    if url:
        try:
            req = urllib.request.Request(
                url, data=json.dumps({"text": text}).encode(),
                headers={"Content-Type": "application/json",
                         **({"Authorization": "Bearer " + os.environ["MODERATION_KEY"]}
                            if os.environ.get("MODERATION_KEY") else {})})
            with urllib.request.urlopen(req, timeout=8) as r:
                j = json.loads(r.read().decode())
            return bool(j.get("ok")), {"provider": "external", "raw_ok": bool(j.get("ok"))}
        except Exception as e:  # 审核服务不可用 → 待审，不公开、不丢弃
            return None, {"provider": "external", "error": type(e).__name__}
    compact = re.sub(r"[\s\W_]+", "", text, flags=re.UNICODE)
    for w in block_words():
        if w and w in compact:
            return False, {"provider": "local", "hit": True}
    if re.search(r"(https?://|www\.|\.com|\.cn|微信|vx|qq[:：]?\d)", text, re.I):
        return False, {"provider": "local", "hit": "contact_or_link"}
    return True, {"provider": "local", "hit": False}


def process_pending():
    """审核恢复后自动处理待审队列：通过则分配位置并公开，拒绝则标记 rejected。"""
    if not os.environ.get("MODERATION_URL"):
        return 0
    rows = _db.execute("SELECT * FROM letters WHERE status='pending' ORDER BY created_at").fetchall()
    done = 0
    for r in rows:
        ok, detail = moderate(r["text"])
        if ok is None:
            break
        with _lock:
            if ok:
                t, kind, seg, idx, x, y = assign_position(r["scroll_id"], r["id"])
                _db.execute("UPDATE letters SET status='approved', kind=?, elem_type=?, "
                            "segment_idx=?, anchor_idx=?, pos_x=?, pos_y=?, moderation=? WHERE id=?",
                            (kind, t, seg, idx, x, y,
                             json.dumps(detail, ensure_ascii=False), r["id"]))
            else:
                _db.execute("UPDATE letters SET status='rejected', moderation=? WHERE id=?",
                            (json.dumps(detail, ensure_ascii=False), r["id"]))
            _db.commit()
        done += 1
    return done


def _pending_loop():
    while True:
        time.sleep(60)
        try:
            process_pending()
        except Exception:
            pass


# ---------------- 身份与卷 ----------------
def get_or_create_user(device_id):
    if not device_id or len(device_id) < 16 or len(device_id) > 128:
        return None
    dh = hashlib.sha256(device_id.encode()).hexdigest()
    with _lock:
        row = _db.execute("SELECT * FROM users WHERE device_hash=?", (dh,)).fetchone()
        if row:
            _db.execute("UPDATE users SET last_seen_at=? WHERE id=?", (now_ms(), row["id"]))
            _db.commit()
            return row
        uid = "u_" + secrets.token_hex(8)
        _db.execute("INSERT INTO users(id,device_hash,created_at,last_seen_at) VALUES(?,?,?,?)",
                    (uid, dh, now_ms(), now_ms()))
        _db.commit()
        return _db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()


RECOVERY_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # 去掉 0/O/1/I/L 等易混字符


def gen_recovery_code():
    raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(20))
    return "-".join(raw[i:i + 5] for i in range(0, 20, 5))


def _norm_code(code):
    return re.sub(r"[^A-Z0-9]", "", str(code).upper())


def set_recovery_code(scroll_id):
    """生成并保存恢复码的加盐哈希，返回明文（仅此一次展示）。"""
    code = gen_recovery_code()
    norm = _norm_code(code)
    salt = secrets.token_hex(16)
    digest = hashlib.sha256((salt + "|" + norm).encode()).hexdigest()
    lookup = hashlib.sha256(norm.encode()).hexdigest()
    with _lock:
        _db.execute("UPDATE scrolls SET recovery_salt=?, recovery_hash=?, recovery_lookup=? "
                    "WHERE id=?", (salt, digest, lookup, scroll_id))
        _db.commit()
    return code


def my_scroll(user_id, create=False):
    row = _db.execute("SELECT * FROM scrolls WHERE owner_id=?", (user_id,)).fetchone()
    if row or not create:
        return row
    sid = secrets.token_urlsafe(9)  # 12 字符不可猜
    with _lock:
        _db.execute("INSERT INTO scrolls(id,owner_id,created_at,updated_at) VALUES(?,?,?,?)",
                    (sid, user_id, now_ms(), now_ms()))
        _db.commit()
    row = _db.execute("SELECT * FROM scrolls WHERE id=?", (sid,)).fetchone()
    row = dict(row)
    row["_recovery_code"] = set_recovery_code(sid)
    return row


def letter_json(r, praises, my_id):
    return {
        "id": r["id"], "text": r["text"], "seal": r["seal"], "ink": r["ink"],
        "layout": r["layout"], "author": r["author_name"], "time": r["created_at"],
        "mine": r["author_id"] == my_id, "hidden": bool(r["hidden"]),
        "custom": json.loads(r["custom_seal"]) if r["custom_seal"] else None,
        "chant": ({"replyTo": r["chant_reply_to"], "seq": r["chant_seq"]}
                  if r["chant_reply_to"] else None),
        "stamp": praises.get(r["id"], []),
        "spriteId": r["sprite_id"], "scale": r["scale"] if r["scale"] is not None else 1.0,
        "rotation": r["rotation"] or 0.0,
        "pos": {"seg": r["segment_idx"], "kind": r["kind"], "type": r["elem_type"],
                "x": r["pos_x"], "y": r["pos_y"], "idx": r["anchor_idx"],
                "custom": bool(r["pos_custom"])},
    }


# ---- 底图意象自由搭建（scene_entities）：只存被拖动过的意象，未存 = 原图默认位 ----
ENTITY_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{0,39}$")   # 仅格式校验，白名单在 P7 定


def scene_json(scroll_id):
    """整卷 scene 全量：{entityId: {x, y, scale}}；没有记录时为 {}。"""
    rows = _db.execute(
        "SELECT entity_id, x, y, scale FROM scene_entities WHERE scroll_id=? "
        "ORDER BY entity_id", (scroll_id,)).fetchall()
    return {r["entity_id"]: {"x": r["x"], "y": r["y"], "scale": r["scale"]} for r in rows}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---- helpers ----
    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 200_000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode() or "{}")
        except Exception:
            return {}

    def client_ip(self):
        if os.environ.get("TRUST_PROXY") == "1":
            xff = self.headers.get("X-Forwarded-For", "")
            if xff:
                return xff.split(",")[0].strip()
        return self.client_address[0]

    def user(self):
        return get_or_create_user(self.headers.get("X-Device-Id", ""))

    def require_user(self):
        u = self.user()
        if not u:
            self.send_json({"error": "缺少设备标识"}, 401)
        return u

    # ---- routing ----
    def do_GET(self):
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            return self.api_get(u)
        return self.serve_static(u.path)

    def do_POST(self):
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            return self.api_write(u, "POST")
        self.send_json({"error": "not found"}, 404)

    def do_PATCH(self):
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            return self.api_write(u, "PATCH")
        self.send_json({"error": "not found"}, 404)

    def serve_static(self, path):
        if path in ("/", "/mine", "/saved", "/poster"):
            path = "/index.html"
        fp = (SITE / path.lstrip("/")).resolve()
        if SITE not in fp.parents and fp != SITE:
            return self.send_json({"error": "forbidden"}, 403)
        if not fp.is_file():
            return self.send_json({"error": "not found"}, 404)
        data = fp.read_bytes()
        if fp.name == "index.html":
            # 给 scene-bg.js 加版本戳，避免手机浏览器按 24h 缓存拿到旧底图
            sb = SITE / "scene-bg.js"
            if sb.is_file():
                v = "%d_%d" % (sb.stat().st_mtime_ns, sb.stat().st_size)
                data = data.replace(b'<script src="scene-bg.js"></script>',
                                    ('<script src="scene-bg.js?v=%s"></script>' % v).encode())
        ctype = {".html": "text/html; charset=utf-8", ".webp": "image/webp",
                 ".png": "image/png",
                 ".js": "text/javascript", ".css": "text/css"}.get(fp.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache" if fp.suffix == ".html" else "public,max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def api_get(self, u):
        user = self.require_user()
        if not user:
            return
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)", u.path)
        if u.path == "/api/session":
            mine = my_scroll(user["id"])
            return self.send_json({"userId": user["id"],
                                   "myScrollId": mine["id"] if mine else None})
        if u.path == "/api/saved":
            rows = _db.execute(
                "SELECT s.id, s.title, v.last_seen_at, v.saved_at FROM visits v "
                "JOIN scrolls s ON s.id=v.scroll_id WHERE v.user_id=? AND v.saved_at IS NOT NULL "
                "ORDER BY v.last_seen_at DESC", (user["id"],)).fetchall()
            return self.send_json({"saved": [dict(r) for r in rows]})
        if m:
            return self.get_scroll(m.group(1), user)
        self.send_json({"error": "not found"}, 404)

    def get_scroll(self, sid, user):
        sc = _db.execute("SELECT * FROM scrolls WHERE id=?", (sid,)).fetchone()
        if not sc or sc["status"] != "active":
            return self.send_json({"error": "这幅卷不存在"}, 404)
        is_owner = sc["owner_id"] == user["id"]
        with _lock:
            _db.execute(
                "INSERT INTO visits(scroll_id,user_id,first_seen_at,last_seen_at) VALUES(?,?,?,?) "
                "ON CONFLICT(scroll_id,user_id) DO UPDATE SET last_seen_at=excluded.last_seen_at, "
                "visit_count=visit_count+1", (sid, user["id"], now_ms(), now_ms()))
            _db.commit()
        visit = _db.execute("SELECT * FROM visits WHERE scroll_id=? AND user_id=?",
                            (sid, user["id"])).fetchone()
        rows = _db.execute(
            "SELECT * FROM letters WHERE scroll_id=? AND status='approved' "
            "ORDER BY created_at, id", (sid,)).fetchall()
        if not is_owner:
            rows = [r for r in rows if not r["hidden"]]
        praises = {}
        for p in _db.execute(
                "SELECT p.letter_id, p.created_at FROM praises p JOIN letters l ON l.id=p.letter_id "
                "WHERE l.scroll_id=? ORDER BY p.created_at", (sid,)).fetchall():
            praises.setdefault(p["letter_id"], []).append({"by": "过客", "char": "賞", "t": p["created_at"]})
        stamps = [dict(r) for r in _db.execute(
            "SELECT id,seal,custom,x,y,rot,created_at AS time FROM stamps WHERE scroll_id=? "
            "ORDER BY created_at", (sid,)).fetchall()]
        for s in stamps:
            s["custom"] = json.loads(s["custom"]) if s["custom"] else None
        zero_should = time.time() >= ZERO_TS and not visit["zero_tide_played_at"]
        self.send_json({
            "scroll": {"id": sc["id"], "title": sc["title"],
                       "guestbookOpen": bool(sc["guestbook_open"]), "version": sc["version"]},
            "role": "owner" if is_owner else "visitor",
            "letters": [letter_json(r, praises, user["id"]) for r in rows],
            "stamps": stamps,
            "scene": scene_json(sid),
            "saved": bool(visit["saved_at"]),
            "zeroShouldPlay": bool(zero_should),
            "springRevealed": spring_revealed(),
            "dailyLimit": DAILY_LIMIT,
        })

    def api_write(self, u, method):
        user = self.require_user()
        if not user:
            return
        body = self.read_json()
        if u.path == "/api/scrolls" and method == "POST":
            sc = my_scroll(user["id"], create=True)
            out = {"scrollId": sc["id"]}
            if isinstance(sc, dict) and sc.get("_recovery_code"):
                out["recoveryCode"] = sc["_recovery_code"]  # 只展示一次
            return self.send_json(out)
        if u.path == "/api/recover" and method == "POST":
            return self.act_recover(user, body)
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)/recovery-code", u.path)
        if m and method == "POST":
            sc = _db.execute("SELECT * FROM scrolls WHERE id=?", (m.group(1),)).fetchone()
            if not sc or sc["owner_id"] != user["id"]:
                return self.send_json({"error": "not found"}, 404)
            return self.send_json({"recoveryCode": set_recovery_code(sc["id"])})
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)/(letters|praise|stamps|save|zero-played|guestbook)", u.path)
        if m and method == "POST":
            sid, action = m.group(1), m.group(2)
            sc = _db.execute("SELECT * FROM scrolls WHERE id=?", (sid,)).fetchone()
            if not sc:
                return self.send_json({"error": "这幅卷不存在"}, 404)
            return getattr(self, "act_" + action.replace("-", "_"))(sc, user, body)
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)/letters/([\w\-]+)/(pos|hide|delete)", u.path)
        if m and method in ("POST", "PATCH"):
            sid, lid, action = m.groups()
            sc = _db.execute("SELECT * FROM scrolls WHERE id=?", (sid,)).fetchone()
            if not sc:
                return self.send_json({"error": "这幅卷不存在"}, 404)
            if sc["owner_id"] != user["id"]:
                return self.send_json({"error": "not found"}, 404)
            return getattr(self, "owner_" + action)(sc, lid, body)
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)/scene/reset-all", u.path)
        if m and method == "POST":
            return self.owner_scene(m.group(1), None, user, body)
        m = re.fullmatch(r"/api/scrolls/([\w\-]+)/scene/([\w\-]+)", u.path)
        if m and method == "POST":
            return self.owner_scene(m.group(1), m.group(2), user, body)
        self.send_json({"error": "not found"}, 404)

    def act_recover(self, user, body):
        keys = [hash_key("dev:" + self.headers.get("X-Device-Id", "")),
                hash_key("ip:" + self.client_ip())]
        if rate_limited("recover", keys, 5, 3600_000):
            return self.send_json({"error": "尝试太频繁，请一小时后再试"}, 429)
        rate_record("recover", keys)
        norm = _norm_code(body.get("code", ""))
        if len(norm) < 16:
            return self.send_json({"error": "恢复码不正确"}, 404)
        lookup = hashlib.sha256(norm.encode()).hexdigest()
        sc = _db.execute("SELECT * FROM scrolls WHERE recovery_lookup=?", (lookup,)).fetchone()
        if not sc or not sc["recovery_hash"]:
            return self.send_json({"error": "恢复码不正确"}, 404)
        digest = hashlib.sha256((sc["recovery_salt"] + "|" + norm).encode()).hexdigest()
        if not hmac.compare_digest(digest, sc["recovery_hash"]):
            return self.send_json({"error": "恢复码不正确"}, 404)
        if sc["owner_id"] == user["id"]:
            return self.send_json({"scrollId": sc["id"], "alreadyOwner": True})
        mine = my_scroll(user["id"])
        if mine:
            return self.send_json(
                {"error": "这台设备已有自己的卷，先用无痕窗口或清缓存后再找回"}, 409)
        with _lock:
            _db.execute("UPDATE scrolls SET owner_id=?, updated_at=? WHERE id=?",
                        (user["id"], now_ms(), sc["id"]))
            _db.commit()
        # 轮换恢复码：旧码立即失效，新码只展示一次
        new_code = set_recovery_code(sc["id"])
        return self.send_json({"scrollId": sc["id"], "recoveryCode": new_code})

    # ---- visitor/owner actions ----
    def act_sprite(self, sc, user, body):
        """卷主新建一幅 sprite 意象（不发文字，不走审核，不占留言名额池）。"""
        sid = str(body.get("spriteId", "")).strip()
        if sid not in ZONE["SPRITE_META"]:
            return self.send_json({"error": "未知意象"}, 400)
        t = ZONE["SPRITE_META"][sid]
        scale = clamp_scale(body.get("scale", 1.0))
        total = _db.execute("SELECT COUNT(*) c FROM letters WHERE scroll_id=? AND status='approved'",
                            (sc["id"],)).fetchone()["c"]
        if total >= SCROLL_LETTER_CAP:
            return self.send_json({"error": "这幅卷已题满"}, 429)
        lid = "L" + secrets.token_hex(6)
        if body.get("x") is not None and body.get("y") is not None:
            x, y = float(body["x"]), float(body["y"])
            if not (0 <= x <= W) or not (0 <= y <= H):
                return self.send_json({"error": "位置超出卷面"}, 400)
            ok, reason = landing_ok(t, 0, x, y, scale,
                                    _others_for(sc["id"], 0, exclude_id=lid))
            if not ok:
                return self.send_json({"error": ZONE_ERR.get(reason, "此处落不得这一物")}, 400)
            seg = 0
        else:
            x, y, seg = default_pos(sc["id"], lid, t, scale)
        with _lock:
            _db.execute(
                "INSERT INTO letters(id,scroll_id,author_id,text,seal,ink,layout,author_name,"
                "kind,elem_type,segment_idx,anchor_idx,pos_x,pos_y,pos_custom,sprite_id,scale,"
                "rotation,status,created_at,ip_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (lid, sc["id"], user["id"], "", "福", "dark", "vertical", "我",
                 "sprite", t, seg, 0, x, y, 1, sid, scale, 0.0, "approved", now_ms(), ""))
            _db.commit()
        row = _db.execute("SELECT * FROM letters WHERE id=?", (lid,)).fetchone()
        self.send_json({"letter": letter_json(row, {}, user["id"])}, 201)

    def act_letters(self, sc, user, body):
        is_owner = sc["owner_id"] == user["id"]
        if body.get("kind") == "sprite":
            if not is_owner:
                return self.send_json({"error": "not found"}, 404)
            return self.act_sprite(sc, user, body)
        if not is_owner and not sc["guestbook_open"]:
            return self.send_json({"error": "卷主已关闭留言入口"}, 403)
        text = str(body.get("text", "")).strip()
        if not text:
            return self.send_json({"error": "先写下一句愿吧"}, 400)
        if len(text) > 30:
            return self.send_json({"error": "单条留言最多 30 字"}, 400)
        ip_hash = hash_key("ip:" + self.client_ip())
        total = _db.execute("SELECT COUNT(*) c FROM letters WHERE scroll_id=? AND status='approved'",
                            (sc["id"],)).fetchone()["c"]
        if total >= SCROLL_LETTER_CAP:
            return self.send_json({"error": "这幅卷已题满"}, 429)
        if not is_owner:
            day0 = datetime.now(TZ8).replace(hour=0, minute=0, second=0, microsecond=0)
            since = int(day0.timestamp() * 1000)
            cnt = _db.execute(
                "SELECT COUNT(*) c FROM letters WHERE scroll_id=? AND author_id=? AND created_at>=?",
                (sc["id"], user["id"], since)).fetchone()["c"]
            if cnt >= DAILY_LIMIT:
                return self.send_json({"error": f"今日已在这幅卷留了 {DAILY_LIMIT} 条，明日再来"}, 429)
            ip_scroll = _db.execute(
                "SELECT COUNT(*) c FROM letters WHERE scroll_id=? AND ip_hash=? AND created_at>=?",
                (sc["id"], ip_hash, since)).fetchone()["c"]
            ip_all = _db.execute(
                "SELECT COUNT(*) c FROM letters WHERE ip_hash=? AND created_at>=?",
                (ip_hash, since)).fetchone()["c"]
            if ip_scroll >= IP_SCROLL_DAILY_LIMIT or ip_all >= IP_DAILY_LIMIT:
                return self.send_json({"error": "今日留言太频繁，明日再来"}, 429)
        process_pending()
        ok, detail = moderate(text + " " + str(body.get("author", "")))
        if ok is False:
            return self.send_json({"error": "这句未能通过内容审核，换一句试试"}, 422)
        lid = "L" + secrets.token_hex(6)
        chant = body.get("chant") or {}
        reply_to = chant.get("replyTo") if isinstance(chant, dict) else None
        seq = None
        if reply_to:
            seq = _db.execute("SELECT COUNT(*) c FROM letters WHERE chant_reply_to=?",
                              (reply_to,)).fetchone()["c"] + 1
        pending = ok is None
        with _lock:
            if pending:
                t, kind, seg, idx, x, y = type_of(lid), "anchor", 0, 0, 0.0, 0.0
            else:
                t, kind, seg, idx, x, y = assign_position(sc["id"], lid)
            _db.execute(
                "INSERT INTO letters(id,scroll_id,author_id,text,seal,ink,layout,author_name,"
                "custom_seal,chant_reply_to,chant_seq,kind,elem_type,segment_idx,anchor_idx,"
                "pos_x,pos_y,status,moderation,created_at,ip_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (lid, sc["id"], user["id"], text,
                 str(body.get("seal", "福"))[:2],
                 body.get("ink") if body.get("ink") in ("light", "dark", "red") else "dark",
                 body.get("layout") if body.get("layout") in ("wuyan", "qiyan") else "vertical",
                 ("我" if is_owner else str(body.get("author", "过客"))[:8] or "过客"),
                 json.dumps(body["custom"], ensure_ascii=False) if body.get("custom") else None,
                 reply_to, seq, kind, t, seg, idx, x, y,
                 "pending" if pending else "approved",
                 json.dumps(detail, ensure_ascii=False), now_ms(), ip_hash))
            _db.commit()
        if pending:
            return self.send_json({"pending": True,
                                   "message": "审核服务暂不可用，留言已进入待审，通过后会出现在卷上"}, 202)
        row = _db.execute("SELECT * FROM letters WHERE id=?", (lid,)).fetchone()
        self.send_json({"letter": letter_json(row, {}, user["id"])}, 201)

    def act_praise(self, sc, user, body):
        lid = str(body.get("letterId", ""))
        row = _db.execute("SELECT * FROM letters WHERE id=? AND scroll_id=? AND status='approved'",
                          (lid, sc["id"])).fetchone()
        if not row:
            return self.send_json({"error": "题跋不存在"}, 404)
        with _lock:
            cur = _db.execute("DELETE FROM praises WHERE letter_id=? AND user_id=?",
                              (lid, user["id"]))
            praised = cur.rowcount == 0
            if praised:
                _db.execute("INSERT INTO praises(letter_id,user_id,created_at) VALUES(?,?,?)",
                            (lid, user["id"], now_ms()))
            _db.commit()
        cnt = _db.execute("SELECT COUNT(*) c FROM praises WHERE letter_id=?", (lid,)).fetchone()["c"]
        self.send_json({"praised": praised, "count": cnt})

    def act_stamps(self, sc, user, body):
        x, y = float(body.get("x", -1)), float(body.get("y", -1))
        seg = int(x // W)
        if seg < 0 or y < 34 or y > H - 34 or in_forbidden(seg, x - seg * W, y):
            return self.send_json({"error": "此处不宜落印"}, 400)
        sid = "S" + secrets.token_hex(6)
        with _lock:
            _db.execute("INSERT INTO stamps(id,scroll_id,user_id,seal,custom,x,y,rot,created_at) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        (sid, sc["id"], user["id"], str(body.get("seal", "福"))[:2],
                         json.dumps(body["custom"], ensure_ascii=False) if body.get("custom") else None,
                         x, y, float(body.get("rot", 0)), now_ms()))
            _db.commit()
        self.send_json({"stampId": sid}, 201)

    def act_save(self, sc, user, body):
        with _lock:
            _db.execute(
                "INSERT INTO visits(scroll_id,user_id,first_seen_at,last_seen_at,saved_at) VALUES(?,?,?,?,?) "
                "ON CONFLICT(scroll_id,user_id) DO UPDATE SET saved_at=excluded.saved_at",
                (sc["id"], user["id"], now_ms(), now_ms(), now_ms()))
            _db.commit()
        self.send_json({"saved": True})

    def act_zero_played(self, sc, user, body):
        with _lock:
            _db.execute(
                "INSERT INTO visits(scroll_id,user_id,first_seen_at,last_seen_at,zero_tide_played_at) "
                "VALUES(?,?,?,?,?) ON CONFLICT(scroll_id,user_id) DO UPDATE SET "
                "zero_tide_played_at=COALESCE(visits.zero_tide_played_at, excluded.zero_tide_played_at)",
                (sc["id"], user["id"], now_ms(), now_ms(), now_ms()))
            _db.commit()
        self.send_json({"ok": True})

    def act_guestbook(self, sc, user, body):
        if sc["owner_id"] != user["id"]:
            return self.send_json({"error": "not found"}, 404)
        open_ = 1 if body.get("open") else 0
        with _lock:
            _db.execute("UPDATE scrolls SET guestbook_open=?, updated_at=? WHERE id=?",
                        (open_, now_ms(), sc["id"]))
            _db.commit()
        self.send_json({"guestbookOpen": bool(open_)})

    # ---- owner-only letter management ----
    def owner_pos(self, sc, lid, body):
        row = _db.execute("SELECT * FROM letters WHERE id=? AND scroll_id=?",
                          (lid, sc["id"])).fetchone()
        if not row:
            return self.send_json({"error": "意象不存在"}, 404)
        t = letter_type(row)
        scale = clamp_scale(body.get("scale", row["scale"] if row["scale"] is not None else 1.0))
        if body.get("reset"):
            x, y, seg = default_pos(sc["id"], lid, t, scale)
        else:
            seg = int(body.get("seg", row["segment_idx"] or 0))
            x = float(body.get("x", row["pos_x"]))
            y = float(body.get("y", row["pos_y"]))
            if seg < 0 or not (0 <= x <= W) or not (0 <= y <= H):
                return self.send_json({"error": "位置超出卷面"}, 400)
            ok, reason = landing_ok(t, seg, x, y, scale,
                                    _others_for(sc["id"], seg, exclude_id=lid))
            if not ok:
                return self.send_json({"error": ZONE_ERR.get(reason, "此处落不得这一物")}, 400)
        with _lock:
            cur = _db.execute(
                "UPDATE letters SET segment_idx=?, pos_x=?, pos_y=?, pos_custom=?, scale=? "
                "WHERE id=? AND scroll_id=?",
                (seg, x, y, 0 if body.get("reset") else 1, scale, lid, sc["id"]))
            _db.execute("UPDATE scrolls SET version=version+1, updated_at=? WHERE id=?",
                        (now_ms(), sc["id"]))
            _db.commit()
        if cur.rowcount == 0:
            return self.send_json({"error": "意象不存在"}, 404)
        row = _db.execute("SELECT * FROM letters WHERE id=?", (lid,)).fetchone()
        praises = {lid: [p["user_id"] for p in
                         _db.execute("SELECT user_id FROM praises WHERE letter_id=?", (lid,))]}
        self.send_json({"ok": True, "letter": letter_json(row, praises, sc["owner_id"])})

    def owner_hide(self, sc, lid, body):
        hidden = 1 if body.get("hidden", True) else 0
        with _lock:
            cur = _db.execute("UPDATE letters SET hidden=? WHERE id=? AND scroll_id=?",
                              (hidden, lid, sc["id"]))
            _db.commit()
        if cur.rowcount == 0:
            return self.send_json({"error": "题跋不存在"}, 404)
        self.send_json({"hidden": bool(hidden)})

    def owner_delete(self, sc, lid, body):
        with _lock:
            _db.execute("DELETE FROM praises WHERE letter_id=?", (lid,))
            cur = _db.execute("DELETE FROM letters WHERE id=? AND scroll_id=?", (lid, sc["id"]))
            _db.commit()
        if cur.rowcount == 0:
            return self.send_json({"error": "题跋不存在"}, 404)
        self.send_json({"deleted": True})

    # ---- 卷主：底图意象自由搭建（scene）----
    def owner_scene(self, sid, entity_id, user, body):
        """entity_id 为 None 即整卷重置（/scene/reset-all）。仅卷主可调，否则一律 404。"""
        sc = _db.execute("SELECT * FROM scrolls WHERE id=?", (sid,)).fetchone()
        if not sc or sc["owner_id"] != user["id"]:
            return self.send_json({"error": "not found"}, 404)
        if entity_id is None:
            with _lock:
                _db.execute("DELETE FROM scene_entities WHERE scroll_id=?", (sc["id"],))
                _db.commit()
            return self.send_json({"ok": True, "scene": {}})
        if not ENTITY_ID_RE.fullmatch(entity_id):
            return self.send_json({"error": "意象编号不合法"}, 400)
        if body.get("reset"):
            with _lock:
                _db.execute("DELETE FROM scene_entities WHERE scroll_id=? AND entity_id=?",
                            (sc["id"], entity_id))
                _db.commit()
            return self.send_json({"ok": True, "scene": scene_json(sc["id"])})
        try:
            x, y = float(body.get("x")), float(body.get("y"))
        except (TypeError, ValueError):
            return self.send_json({"error": "坐标不合法"}, 400)
        if not (0 <= x <= ZONE["W"]) or not (0 <= y <= ZONE["H"]):
            return self.send_json({"error": "位置超出卷面"}, 400)
        row = _db.execute("SELECT scale FROM scene_entities WHERE scroll_id=? AND entity_id=?",
                          (sc["id"], entity_id)).fetchone()
        if body.get("scale") is not None:
            scale = clamp_scale(body["scale"])
        else:  # 未传 scale 时沿用已存的缩放（新意象默认 1.0）
            scale = row["scale"] if row else 1.0
        with _lock:
            _db.execute(
                "INSERT INTO scene_entities(scroll_id,entity_id,x,y,scale,updated_at) "
                "VALUES(?,?,?,?,?,?) ON CONFLICT(scroll_id,entity_id) DO UPDATE SET "
                "x=excluded.x, y=excluded.y, scale=excluded.scale, updated_at=excluded.updated_at",
                (sc["id"], entity_id, x, y, scale, now_ms()))
            _db.commit()
        self.send_json({"ok": True, "scene": scene_json(sc["id"])})


if __name__ == "__main__":
    threading.Thread(target=_pending_loop, daemon=True).start()
    print(f"千里江山服务端 http://0.0.0.0:{PORT}  site={SITE} db={DB_PATH}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
