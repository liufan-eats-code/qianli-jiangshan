#!/usr/bin/env python3
"""接口回归：起临时服务，跑通每人一卷全流程。python3 tests/test_api.py"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error
import socket
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _free_base():
    """找一段连续 4 个空闲端口，避免与本机其他服务撞端口。"""
    for _ in range(100):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        p = s.getsockname()[1]
        s.close()
        holds = []
        try:
            for k in range(4):
                t = socket.socket()
                t.bind(("127.0.0.1", p + k))
                holds.append(t)
            return p
        except OSError:
            continue
        finally:
            for h in holds:
                h.close()
    raise RuntimeError("找不到连续空闲端口")


PORT = _free_base()
BASE = f"http://127.0.0.1:{PORT}"


def call(method, path, device, body=None):
    req = urllib.request.Request(
        BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "X-Device-Id": device})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def main():
    db = tempfile.mktemp(suffix=".db")
    env = {**os.environ, "PORT": str(PORT), "QIANLI_DB": db}
    proc = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            try:
                call("GET", "/api/session", "owner-device-00000001")
                break
            except Exception:
                time.sleep(0.1)
        owner, guest = "owner-device-00000001", "guest-device-00000002"
        code, sess = call("GET", "/api/session", owner)
        assert code == 200 and sess["myScrollId"] is None, sess
        code, made = call("POST", "/api/scrolls", owner, {})
        sid = made["scrollId"]
        assert code == 200 and len(sid) >= 12, made
        code, again = call("POST", "/api/scrolls", owner, {})
        assert again["scrollId"] == sid, "一人一卷"
        code, view = call("GET", f"/api/scrolls/{sid}", owner)
        assert view["role"] == "owner" and view["letters"] == [], view
        code, view = call("GET", f"/api/scrolls/{sid}", guest)
        assert view["role"] == "visitor", view
        # 访客留言 + 默认位置
        code, j = call("POST", f"/api/scrolls/{sid}/letters", guest,
                       {"text": "愿新年胜旧年", "seal": "福"})
        assert code == 201 and j["letter"]["pos"]["kind"] in ("anchor", "text"), j
        lid = j["letter"]["id"]
        # 30 字上限 / 审核拦截 / 每日 3 条
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", guest, {"text": "愿" * 31})
        assert code == 400
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", guest, {"text": "加微信聊聊"})
        assert code == 422
        for i in range(2):
            code, j = call("POST", f"/api/scrolls/{sid}/letters", guest,
                           {"text": f"第{i+2}句愿", "chant": {"replyTo": lid}})
            assert code == 201 and j["letter"]["chant"]["seq"] == i + 1, j
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", guest, {"text": "第四句"})
        assert code == 429, "每日上限"
        # 卷主留言不限频
        code, j = call("POST", f"/api/scrolls/{sid}/letters", owner, {"text": "卷主自留"})
        assert code == 201 and j["letter"]["mine"], j
        # 赏印开关
        code, j = call("POST", f"/api/scrolls/{sid}/praise", guest, {"letterId": lid})
        assert j == {"praised": True, "count": 1}, j
        code, j = call("POST", f"/api/scrolls/{sid}/praise", guest, {"letterId": lid})
        assert j == {"praised": False, "count": 0}, j
        # 访客不能摆放/开关；卷主可以，禁区拒绝
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{lid}/pos", guest,
                       {"seg": 0, "x": 1000, "y": 1000})
        assert code == 404  # 访客调用卷主接口统一 404
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{lid}/pos", owner,
                       {"seg": 0, "x": 0.621 * 4096, "y": 0.28 * 1462})
        assert code == 400, "红日禁区"
        # 清场：只留 lid，后续落点/间距断言不受随机默认锚点干扰
        _, v0 = call("GET", f"/api/scrolls/{sid}", owner)
        for other in v0["letters"]:
            if other["id"] != lid:
                call("POST", f"/api/scrolls/{sid}/letters/{other['id']}/delete", owner, {})
        mv = None
        for mx, my in ((1475, 1213), (1475, 1190), (1802, 1213), (1150, 1250),
                       (1000, 1200), (2000, 1050), (1950, 1120), (1750, 1000), (2300, 950)):
            code, j = call("POST", f"/api/scrolls/{sid}/letters/{lid}/pos", owner,
                           {"seg": 0, "x": mx, "y": my})
            if code == 200:
                mv = (mx, my)
                break
        assert code == 200, j
        code, view = call("GET", f"/api/scrolls/{sid}", guest)
        moved = [l for l in view["letters"] if l["id"] == lid][0]
        assert moved["pos"]["x"] == mv[0] and moved["pos"]["custom"], moved
        # 隐藏：访客看不见，卷主看得见
        call("POST", f"/api/scrolls/{sid}/letters/{lid}/hide", owner, {"hidden": True})
        _, gv = call("GET", f"/api/scrolls/{sid}", guest)
        _, ov = call("GET", f"/api/scrolls/{sid}", owner)
        assert all(l["id"] != lid for l in gv["letters"])
        assert any(l["id"] == lid and l["hidden"] for l in ov["letters"])
        call("POST", f"/api/scrolls/{sid}/letters/{lid}/hide", owner, {"hidden": False})
        # 关闭留言入口
        call("POST", f"/api/scrolls/{sid}/guestbook", owner, {"open": False})
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", "guest-device-00000003",
                       {"text": "还能留吗"})
        assert code == 403  # 留言入口关闭
        call("POST", f"/api/scrolls/{sid}/guestbook", owner, {"open": True})
        # 存入我留过的卷
        call("POST", f"/api/scrolls/{sid}/save", guest, {})
        code, j = call("GET", "/api/saved", guest)
        assert any(x["id"] == sid for x in j["saved"]), j
        # 落印禁区
        code, _ = call("POST", f"/api/scrolls/{sid}/stamps", guest,
                       {"x": 0.621 * 4096, "y": 0.28 * 1462})
        assert code == 400
        code, _ = call("POST", f"/api/scrolls/{sid}/stamps", guest, {"x": 800, "y": 1200})
        assert code == 201
        # 删除
        code, j = call("POST", f"/api/scrolls/{sid}/letters/{lid}/delete", owner, {})
        assert j["deleted"]
        # ---- 题款禁区与类型落点 ----
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{lid}/pos", owner,
                       {"seg": 0, "x": 0.978 * 4096, "y": 0.85 * 1462})
        assert code in (400, 404), code  # lid 已删除时 404；未删时题款禁区 400
        # ～ 意象定制：卷主新建 sprite 行（不走留言/审核/名额池）～
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", guest,
                       {"kind": "sprite", "spriteId": "boat-01"})
        assert code == 404, "访客不能造意象"
        code, _ = call("POST", f"/api/scrolls/{sid}/letters", owner,
                       {"kind": "sprite", "spriteId": "nope-01"})
        assert code == 400, "未知意象"
        code, bj = call("POST", f"/api/scrolls/{sid}/letters", owner,
                        {"kind": "sprite", "spriteId": "boat-01"})
        assert code == 201 and bj["letter"]["spriteId"] == "boat-01", bj
        boat = bj["letter"]["id"]
        code, tj = call("POST", f"/api/scrolls/{sid}/letters", owner,
                        {"kind": "sprite", "spriteId": "tree-01"})
        assert code == 201 and tj["letter"]["pos"]["type"] == "tree", tj
        tree = tj["letter"]["id"]
        code, sj = call("POST", f"/api/scrolls/{sid}/letters", owner,
                        {"kind": "sprite", "spriteId": "stele-01", "scale": 5})
        assert code == 201 and sj["letter"]["scale"] == 1.6, "scale 夹到上限"
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{boat}/pos", owner,
                       {"seg": 0, "x": 800, "y": 300})
        assert code == 400, "小舟不能上山"
        # 水域内找一处不与既有意象相挤的落点（1% 细网格扫描；
        # 可落水域被原图固定物切成几段，粗网格会因随机默认位偶发全撞）
        for by in range(71, 85):
            for bx in range(32, 59):
                code, _ = call("POST", f"/api/scrolls/{sid}/letters/{boat}/pos", owner,
                               {"seg": 0, "x": bx / 100 * 4096, "y": by / 100 * 1462})
                if code == 200:
                    break
            if code == 200:
                break
        assert code == 200, "小舟落水域"
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{tree}/pos", owner,
                       {"seg": 0, "x": 2000, "y": 1400})
        assert code == 400, "树不能落前景深水"
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{tree}/pos", owner,
                       {"seg": 0, "x": 0.978 * 4096, "y": 0.85 * 1462})
        assert code == 400, "题款禁区"
        # 归位：走默认位（pos_custom 归零）
        code, rj = call("POST", f"/api/scrolls/{sid}/letters/{boat}/pos", owner,
                        {"reset": True})
        assert code == 200 and rj["letter"]["pos"]["custom"] is False, rj
        # 归位确定性：再点一次归位，位置完全一致
        code, rj2 = call("POST", f"/api/scrolls/{sid}/letters/{boat}/pos", owner,
                         {"reset": True})
        assert code == 200 and (rj2["letter"]["pos"]["x"], rj2["letter"]["pos"]["y"]) == \
            (rj["letter"]["pos"]["x"], rj["letter"]["pos"]["y"]), (rj, rj2)
        # 访客调用卷主 pos 一律 404（不区分不存在与非卷主）
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{boat}/pos", guest,
                       {"seg": 0, "x": 1200, "y": 1200})
        assert code == 404, "访客不能摆位"
        # 兼容：旧请求体只有 x、y（无 seg/scale），行为不变
        code, _ = call("POST", f"/api/scrolls/{sid}/letters/{tree}/pos", owner,
                       {"x": 2000, "y": 1200})
        assert code in (200, 400), code
        # ---- 意象自由搭建：底图 scene_entities（P8 服务端存储）----
        code, view = call("GET", f"/api/scrolls/{sid}", owner)
        assert code == 200 and view["scene"] == {}, view.get("scene")
        # 卷主存位（首次即插入），返回更新后的整卷 scene
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner,
                       {"x": 100, "y": 200, "scale": 1.2})
        assert code == 200 and j["ok"] and j["scene"] == {
            "cloud-1": {"x": 100, "y": 200, "scale": 1.2}}, j
        # 再次拖动（更新）：未传 scale 时沿用已存缩放
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner,
                       {"x": 300, "y": 400})
        assert code == 200 and j["scene"]["cloud-1"] == {"x": 300, "y": 400, "scale": 1.2}, j
        # 多实体并存；GET 里出现，访客也看得到卷主摆好的山水
        code, j = call("POST", f"/api/scrolls/{sid}/scene/heron-2", owner,
                       {"x": 4096, "y": 1462})
        assert code == 200 and set(j["scene"]) == {"cloud-1", "heron-2"}, j  # 边界值合法
        code, view = call("GET", f"/api/scrolls/{sid}", guest)
        assert view["scene"]["cloud-1"] == {"x": 300, "y": 400, "scale": 1.2}, view["scene"]
        assert view["scene"]["heron-2"] == {"x": 4096, "y": 1462, "scale": 1.0}, view["scene"]
        code, view = call("GET", f"/api/scrolls/{sid}", owner)
        assert view["scene"]["cloud-1"]["x"] == 300, "GET 里的 scene 与写入一致"
        # scale 夹值 0.6–1.6
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner,
                       {"x": 300, "y": 400, "scale": 9})
        assert j["scene"]["cloud-1"]["scale"] == 1.6, j
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner,
                       {"x": 300, "y": 400, "scale": 0.01})
        assert j["scene"]["cloud-1"]["scale"] == 0.6, j
        # 越界 400（含文案）；非法坐标 400
        for bx, by in ((-1, 100), (4097, 100), (100, -1), (100, 1463)):
            code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner,
                           {"x": bx, "y": by})
            assert code == 400 and j["error"] == "位置超出卷面", (bx, by, code, j)
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner, {"x": "雨", "y": 1})
        assert code == 400 and j["error"] == "坐标不合法", (code, j)
        # entity_id 只校验格式：合法 40 字符可用，非法格式 400
        code, j = call("POST", f"/api/scrolls/{sid}/scene/a" + "0" * 39, owner,
                       {"x": 10, "y": 10})
        assert code == 200 and ("a" + "0" * 39) in j["scene"], j
        for bad in ("Cloud-1", "1cloud", "-bad", "a" * 41, "x" + "_" * 40):
            code, j = call("POST", f"/api/scrolls/{sid}/scene/{bad}", owner, {"x": 10, "y": 10})
            assert code == 400 and j["error"] == "意象编号不合法", (bad, code, j)
        # 单意象归位：删掉这一行，其余保留
        code, j = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", owner, {"reset": True})
        assert code == 200 and j["ok"] and "cloud-1" not in j["scene"], j
        assert "heron-2" in j["scene"], j
        # 全重置：整卷 scene 清空
        code, j = call("POST", f"/api/scrolls/{sid}/scene/reset-all", owner, {})
        assert code == 200 and j == {"ok": True, "scene": {}}, j
        code, view = call("GET", f"/api/scrolls/{sid}", owner)
        assert view["scene"] == {}, view["scene"]
        # 访客/非卷主调用 scene 写接口一律 404（不区分不存在与非卷主）
        code, _ = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", guest, {"x": 100, "y": 100})
        assert code == 404, code
        code, _ = call("POST", f"/api/scrolls/{sid}/scene/cloud-1", guest, {"reset": True})
        assert code == 404, code
        code, _ = call("POST", f"/api/scrolls/{sid}/scene/reset-all", guest, {})
        assert code == 404, code
        code, _ = call("POST", "/api/scrolls/nosuchscroll/scene/cloud-1", owner, {"x": 1, "y": 1})
        assert code == 404, code
        code, _ = call("POST", "/api/scrolls/nosuchscroll/scene/reset-all", owner, {})
        assert code == 404, code
        # 访客调用后卷主数据未被改动
        code, view = call("GET", f"/api/scrolls/{sid}", owner)
        assert view["scene"] == {}, view["scene"]
        # ---- 恢复码 ----
        o2, n2 = "owner2-device-0000004", "newdev-device-0000005"
        code, made2 = call("POST", "/api/scrolls", o2, {})
        sid2, rcode = made2["scrollId"], made2["recoveryCode"]
        assert len(rcode.replace("-", "")) == 20, rcode
        assert not set(rcode) & set("01OIL"), rcode
        # 码不出现在卷响应中
        code, view = call("GET", f"/api/scrolls/{sid2}", o2)
        assert rcode not in json.dumps(view), "恢复码泄漏到响应"
        # 错误码
        code, _ = call("POST", "/api/recover", n2, {"code": "AAAAA-AAAAA-AAAAA-AAAAA"})
        assert code == 404
        # 正确恢复：新设备成卷主，轮换新码
        code, rec = call("POST", "/api/recover", n2, {"code": rcode.lower()})
        assert code == 200 and rec["scrollId"] == sid2 and rec["recoveryCode"] != rcode, rec
        code, view = call("GET", f"/api/scrolls/{sid2}", n2)
        assert view["role"] == "owner", view
        # 旧设备降为访客，卷主接口 404
        code, view = call("GET", f"/api/scrolls/{sid2}", o2)
        assert view["role"] == "visitor", view
        code, _ = call("POST", f"/api/scrolls/{sid2}/guestbook", o2, {"open": False})
        assert code == 404, code
        # 旧码重复使用失效
        code, _ = call("POST", "/api/recover", "third-device-00000006", {"code": rcode})
        assert code == 404
        # 找回限频：每小时 5 次
        for i in range(6):
            code, _ = call("POST", "/api/recover", "brute-device-00000007",
                           {"code": "BBBBB-BBBBB-BBBBB-BBBBB"})
        assert code == 429, code
        # ---- 待审 / IP 限频 / 单卷上限（第二实例）----
        db2 = tempfile.mktemp(suffix=".db")
        env2 = {**os.environ, "PORT": str(PORT + 1), "QIANLI_DB": db2,
                "MODERATION_URL": "http://127.0.0.1:9/moderate",
                "IP_SCROLL_DAILY_LIMIT": "2", "SCROLL_LETTER_CAP": "3"}
        proc2 = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                                 env=env2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            globals()["BASE"] = f"http://127.0.0.1:{PORT + 1}"
            for _ in range(150):
                try:
                    call("GET", "/api/session", "pend-owner-000000001")
                    break
                except Exception:
                    time.sleep(0.1)
            code, made3 = call("POST", "/api/scrolls", "pend-owner-000000001", {})
            sid3 = made3["scrollId"]
            # 审核不可用 → 202 待审，不公开
            code, j = call("POST", f"/api/scrolls/{sid3}/letters",
                           "pend-guest-000000001", {"text": "待审的一句"})
            assert code == 202 and j["pending"], (code, j)
            code, view = call("GET", f"/api/scrolls/{sid3}", "pend-owner-000000001")
            assert view["letters"] == [], "待审不公开"
        finally:
            proc2.terminate()
            if os.path.exists(db2):
                os.unlink(db2)
        # IP 限频与单卷上限（无外部审核的第三实例）
        db3 = tempfile.mktemp(suffix=".db")
        env3 = {**os.environ, "PORT": str(PORT + 2), "QIANLI_DB": db3,
                "IP_SCROLL_DAILY_LIMIT": "2", "SCROLL_LETTER_CAP": "3"}
        env3.pop("MODERATION_URL", None)
        proc3 = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                                 env=env3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            globals()["BASE"] = f"http://127.0.0.1:{PORT + 2}"
            for _ in range(150):
                try:
                    call("GET", "/api/session", "cap-owner-0000000001")
                    break
                except Exception:
                    time.sleep(0.1)
            code, made4 = call("POST", "/api/scrolls", "cap-owner-0000000001", {})
            sid4 = made4["scrollId"]
            for i in range(2):
                code, _ = call("POST", f"/api/scrolls/{sid4}/letters",
                               f"cap-guest-000000000{i}", {"text": f"同IP第{i+1}条"})
                assert code == 201, code
            # 同 IP 换设备第三条 → IP 限频
            code, _ = call("POST", f"/api/scrolls/{sid4}/letters",
                           "cap-guest-0000000009", {"text": "同IP第三条"})
            assert code == 429, code
            # 卷主补满到单卷上限后拒绝
            call("POST", f"/api/scrolls/{sid4}/letters", "cap-owner-0000000001",
                 {"text": "卷主补一条"})
            code, _ = call("POST", f"/api/scrolls/{sid4}/letters",
                           "cap-owner-0000000001", {"text": "超上限"})
            assert code == 429, code
        finally:
            proc3.terminate()
            if os.path.exists(db3):
                os.unlink(db3)
        # ---- 年份对齐：春节切换注入 + 可见文案 ----
        html = (ROOT / "site/index.html").read_text(encoding="utf-8")
        assert "二〇二七春节 · 云开鹿现" in html
        assert "二〇二七元旦" in html
        for bad in ("丁未", "羊"):
            assert bad not in html, f"用户可见文案含 {bad}"
        for iso, expect in (("2999-01-01T00:00:00+08:00", False),
                            ("2020-01-01T00:00:00+08:00", True)):
            db4 = tempfile.mktemp(suffix=".db")
            env4 = {**os.environ, "PORT": str(PORT + 3), "QIANLI_DB": db4,
                    "SPRING_SWITCH_ISO": iso}
            proc4 = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                                     env=env4, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
            try:
                globals()["BASE"] = f"http://127.0.0.1:{PORT + 3}"
                for _ in range(150):
                    try:
                        call("GET", "/api/session", "spring-device-0000001")
                        break
                    except Exception:
                        time.sleep(0.1)
                code, made5 = call("POST", "/api/scrolls", "spring-device-0000001", {})
                code, view = call("GET", f"/api/scrolls/{made5['scrollId']}",
                                  "spring-device-0000001")
                assert view["springRevealed"] is expect, (iso, view)
            finally:
                proc4.terminate()
                if os.path.exists(db4):
                    os.unlink(db4)
        # ---- 常量奇偶：index.html 的 ZONE 与 server.py 的 ZONE 逐项相等 ----
        import ast as _ast
        import re as _re
        hz = json.loads(_re.search(r"const ZONE=(\{.*?\});", html, _re.S).group(1))
        src = (ROOT / "server/server.py").read_text(encoding="utf-8")
        blk = _re.search(r"^ZONE = \{.*?^\}", src, _re.S | _re.M).group(0)
        blk = _re.sub(r"#.*", "", blk)
        sz = _ast.literal_eval(blk.split("=", 1)[1].strip())
        for k in ("W", "H", "FORBID", "FIXED", "LAND", "WATER", "SKY_Y",
                  "BASE_W", "SPRITE_META"):
            assert hz[k] == sz[k], f"前后端常量不一致：{k}"
        # ---- 素材预算：18 件 sprite 齐备、≤60KB、≤1024px ----
        import struct as _struct
        spr = ROOT / "site/sprites"
        assert len(sz["SPRITE_META"]) == 18, sz["SPRITE_META"].keys()
        for sid in sz["SPRITE_META"]:
            fp = spr / f"{sid}.png"
            assert fp.is_file(), f"缺少 {fp}"
            data = fp.read_bytes()
            assert data[:8] == b"\x89PNG\r\n\x1a\n", sid
            w, h = _struct.unpack(">II", data[16:24])
            assert w <= 1024 and h <= 1024 and w == h, (sid, w, h)
            assert len(data) <= 60 * 1024, (sid, len(data))
        # ---- 代码底图 P6b：动态接口齐备、无 Math.random、前端已接动态参数 ----
        sbg = (ROOT / "site/scene-bg.js").read_text(encoding="utf-8")
        for frag in ("setAnim:", "drawStatic:", "drawEntities:", "entities:",
                     "SC_ANIM", "function scClouds", "function scWaterShimmer",
                     "function scCraneFlock", "function scAnimSway",
                     "function scAnimBoat", "function scFallFlow",
                     "function scAnimDeer", "function scAnimPrep"):
            assert frag in sbg, f"scene-bg.js 缺少动态层片段：{frag}"
        assert "Math.random" not in sbg, "代码底图不得使用 Math.random"
        assert "QL_SCENE.setAnim({seed:ScrollCtx.id" in html, "构建代码底图时未按卷号定种子"
        assert "QL_SCENE.drawEntities(ctx,now,{env:breathEnv,reduce:reduceMotion})" in html, \
            "index.html 未把 env/reduce 传给动态层"
        # ---- 迁移：旧库缺 sprite 列时启动自动补齐（幂等）----
        import sqlite3 as _sq
        mport = _free_base()
        db5 = tempfile.mktemp(suffix=".db")
        env5 = {**os.environ, "PORT": str(mport), "QIANLI_DB": db5}
        p5 = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                              env=env5, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
        try:
            globals()["BASE"] = f"http://127.0.0.1:{mport}"
            for _ in range(80):
                try:
                    call("GET", "/api/session", "mig-device-0000000001")
                    break
                except Exception:
                    time.sleep(0.1)
            call("POST", "/api/scrolls", "mig-device-0000000001", {})
            p5.terminate()
            p5.wait(timeout=5)
            con = _sq.connect(db5)
            for col in ("sprite_id", "scale", "rotation"):
                con.execute(f"ALTER TABLE letters DROP COLUMN {col}")
            con.execute("DROP TABLE IF EXISTS scene_entities")  # 造一个缺 scene 表的旧库
            con.commit()
            con.close()
            p5b = subprocess.Popen([sys.executable, str(ROOT / "server/server.py")],
                                   env=env5, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
            try:
                for _ in range(80):
                    try:
                        call("GET", "/api/session", "mig-device-0000000001")
                        break
                    except Exception:
                        time.sleep(0.1)
                con = _sq.connect(db5)
                cols = {r[1] for r in con.execute("PRAGMA table_info(letters)")}
                scols = [r[1] for r in con.execute("PRAGMA table_info(scene_entities)")]
                con.close()
                assert {"sprite_id", "scale", "rotation"} <= cols, cols
                assert scols == ["scroll_id", "entity_id", "x", "y", "scale", "updated_at"], scols
            finally:
                p5b.terminate()
                p5b.wait(timeout=5)
        finally:
            if os.path.exists(db5):
                os.unlink(db5)
        print("ALL API TESTS PASSED")
    finally:
        proc.terminate()
        if os.path.exists(db):
            os.unlink(db)


if __name__ == "__main__":
    main()
