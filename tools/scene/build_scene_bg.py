#!/usr/bin/env python3
"""把 tools/scene/scene.src.js（纯绘制源码）打包成 site/scene-bg.js（浏览器可直接引用的单文件）。

用法：python3 tools/scene/build_scene_bg.py [src] [out]
"""
import pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tools/scene/scene.src.js"
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "site/scene-bg.js"

HEAD = """/* 代码山水底图（P6）—— 由 tools/scene/build_scene_bg.py 从 tools/scene/scene.src.js 生成，勿手改本文件。
   纯 Canvas 2D，无图片、无外链、无随机数（种子随机），输入相同则逐像素一致。
   对外只暴露 window.QL_SCENE = { W, H, render(ctx, vw, vh) }。 */
(function(){
'use strict';
var q=0;
var TAU=Math.PI*2, W=4096, H=1462;
var clamp=function(v,a,b){return v<a?a:(v>b?b:v)};
var smooth01=function(t){t=clamp(t,0,1);return t*t*(3-2*t)};
function hash1(i,s){var n=Math.imul(i|0,374761393)^Math.imul(s|0,668265263);n=Math.imul(n^(n>>>13),1274126177);return ((n^(n>>>16))>>>0)/4294967295}
function vnoise(x,s){var i=Math.floor(x),f=x-i,a=hash1(i,s),b=hash1(i+1,s),u=f*f*(3-2*f);return a+(b-a)*u}
function fbm(x,s,o){var v=0,a=.5,fr=1;o=o||4;for(var i=0;i<o;i++){v+=a*vnoise(x*fr,s+i*37);a*=.5;fr*=2}return v}
function mkRng(seed){var a=seed>>>0;return function(){a|=0;a=a+0x6D2B79F5|0;var t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296}}
var SUN={xp:62.1,yp:28.0,r:84};
"""

FOOT = """
window.QL_SCENE = {
  W: W, H: H,
  /* 静态层：天空 / 山体 / 江面 / 纸纹，整幅一次画进离屏缓存 */
  drawStatic: function(ctx){ scPaintStatic(ctx); },
  /* 实体层：红日 / 云雾 / 飞鹤 / 瀑布 / 桥亭 / 梅 / 渔舟 / 松，逐帧按 id 独立绘制 */
  drawEntities: function(ctx, t, o){ scSetAnim(o || {}); scPaintEnt(ctx, t || 0); },
  /* 动态参数：seed=卷号种子 / env=呼吸包络(零点潮汐 0..1) / reduce=减动效 / fix=固定时间(测试) */
  setAnim: function(o){ scSetAnim(o || {}); },
  /* 一次性整幅渲染（预览、截图用） */
  render: function(ctx, vw, vh){ scScene(ctx, vw, vh); },
  entities: function(){ scBuildEnt(); return SC_ENT; }
};
})();
"""

src = SRC.read_text(encoding="utf-8")
assert "function scScene(" in src, "scene.src.js 缺少 scScene()"
OUT.write_text(HEAD + "\n" + src + FOOT, encoding="utf-8")
print("wrote", OUT, OUT.stat().st_size, "bytes")
