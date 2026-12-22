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
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 18787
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
        for _ in range(50):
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
        code, j = call("POST", f"/api/scrolls/{sid}/letters/{lid}/pos", owner,
                       {"seg": 0, "x": 1000, "y": 1000})
        assert code == 200, j
        code, view = call("GET", f"/api/scrolls/{sid}", guest)
        moved = [l for l in view["letters"] if l["id"] == lid][0]
        assert moved["pos"]["x"] == 1000 and moved["pos"]["custom"], moved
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
        print("ALL API TESTS PASSED")
    finally:
        proc.terminate()
        if os.path.exists(db):
            os.unlink(db)


if __name__ == "__main__":
    main()
