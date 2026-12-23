# 山水重绘迭代：画师代理交接书（PAINT-LOOP）

> 给接手"代码重绘山水"的画师代理（painter）。**权限全开**：你可以看任何图片（包括原图）、
> 读任何文档与代码、跑任何命令、看对比图，也可以按需装工具/查资料。
> 目标只有一个字：**像**。

## 1. 目标

仓库里有一幅 4096×1462 的青绿山水底图 `site/bg.webp`（《千里江山图》风格的仿作）；
页面底图现在由**纯 Canvas 2D 代码**重画（`site/scene-bg.js`，源码 `tools/scene/scene.src.js`）。

**最终验收标准：把代码画出来的和 `site/bg.webp` 并排/叠着看，不仔细看几乎分不出来。**
（不是一个"味道对"的意作，而是尽量贴近这张图：构图、山形、配色、笔触、细节密度、雾带位置、
日、鹤、舟、亭、桥、瀑、松、梅…… 都要对得上。）

## 2. 文件与工具

| 东西 | 位置 |
|---|---|
| 原图（4096×1462） | `site/bg.webp` |
| 原图 1600 宽全景（对比用） | `/tmp/orig_full.png` |
| 原图竖屏机位（780×1688） | `/tmp/orig_p.png` |
| 场景源码（改这个） | `tools/scene/scene.src.js`（约 850 行） |
| 构建 | `python3 tools/scene/build_scene_bg.py` → 写 `site/scene-bg.js`（**HEAD 常量 + 源码 + FOOT 导出，别改坏**） |
| 全景对比 | `node /tmp/scenerender/cmp.js` → `/tmp/cmp_full.png`（上原图、下代码）、`/tmp/v_full.png`（代码 1600 宽） |
| 竖屏机位对比 | 同一条命令 → `/tmp/cmp_p.png`（左原图、右代码）、`/tmp/v_p.png` |
| 指标 | `python3 /tmp/scenerender/metrics.py` → 整体 SSIM / 平均色差 / 4×4 网格 / 高频能量，并写 `/tmp/diff_full.png` |
| 浏览器实拍 | 本地服务 `http://127.0.0.1:8791/`（若没在跑：`cd /root/workplace/qianli-jiangshan && HOST=127.0.0.1 PORT=8791 QIANLI_DB=/tmp/shot.db nohup python3 server/server.py >/tmp/shot-server.log 2>&1 &`），`cd /tmp && python3 shot.py <url> <out.png> <w> <h> <dpr> <waitMs>` |
| 已有历史 | `docs/PLAN-P6-procedural-scene.md`、`docs/assets/p6a3-*.jpg`（第三轮前后的对比） |

局部细看很好用：用 PIL 从 `/tmp/orig_full.png` 和 `/tmp/v_full.png` **同一坐标**裁同一块，
把两块拼成左右对比再 `read_image`（建议裁 400×300 上下的 1:1 局部）。

**基线（2026-12-23，第三轮结束时）**：整体 SSIM `0.3271`，平均绝对色差 `40.6`，
均值 A(194.6,170.6,125.9) / B(193.7,178.0,136.7)，std 54.9 / 51.6，高频比 1.00。
4×4 网格里最差的是第 2 行（y≈1/4~1/2，山体带）：SSIM 只有 0.15~0.31。

## 3. 当前已知的差距（第三轮结束时 lead 的判断，供你起步）

1. 山体内部发空：原图是密皴 + 层叠峰群 + 岩层折线，现在只有淡淡渐变 + 散点。
2. 山形仍然偏"圆丘/馒头"，原图是细碎折面的峭壁峰群，一峰接一峰。
3. 水面大片留白，水纹/倒影/浅滩卷浪太少。
4. 亭/桥/舟/鹤/瀑 有"图标感"：硬边、缺乏墨韵。
5. 松树像贴上去的小图标（原图是成片的小黑团）。
6. 云气/雾带的位置和形状与原图不一致，原图雾更厚、更有形。

## 4. 硬红线（别破）

- **保持导出 API**：`window.QL_SCENE = { W, H, drawStatic(ctx), drawEntities(ctx,t), render(ctx,vw,vh), entities() }`。
  `index.html` 底图渲染就靠这四个方法。
- **实体层不能并回静态层**：`drawEntities` 画的那些实体（红日 1、云雾 6、飞鹤 4、红梅 3、红叶 1、
  瀑布 2、拱桥 1、山亭 1、渔舟 1、松 97，共 117 个）是后面"意象自由拖动"（P8）的抓手，
  每个实体都要有 id / kind / label / box / res / paint，能单独贴图、能改 x/y。
  **你可以改它们的样子、位置、数量，但必须还是独立实体**。
- **性能**：`drawStatic` 只在加载时跑一次（整幅离屏缓存），目前在浏览器里竖屏 `bgMs≈1.0s`、横屏 ≈0.6s
  （4096×1462 设备像素）。别把静态层搞到 >2.5s；实体层是逐帧画的，单帧别超过 ~8ms（会算进动效）。
- **纯代码、确定性**：不许引入外部图片（`site/sprites/` 下已存在的 18 张小图是既有例外，不要新增）、
  不许联网取资源、不许 `Math.random()`（用 `mkRng(seed)` / `hash1` 这类确定性随机）。
- **不要做 git 操作**（不 commit / 不 push / 不 reset），也别改 `server/`、`site/index.html`、
  `docs/` 以外的无关文件。改完 `site/scene-bg.js` 要重新 `python3 tools/scene/build_scene_bg.py`。
- 改完跑一次 `python3 tests/test_api.py`（要 ALL PASS；它校验前后端常量一致与 sprite 预算）。

## 5. 迭代协议（和 lead 的循环）

1. 你改 → 构建 → `node /tmp/scenerender/cmp.js` → 看 `/tmp/cmp_full.png`、`/tmp/cmp_p.png` 与 1:1 局部 →
   自己挑最丑的三处再改，如此至少 3~5 个内部小循环，觉得这一轮明显进步了，**停下来交付**。
2. 交付时回一段：本轮改了什么（列表）＋指标前后对比（SSIM/色差/高频）＋你觉得还差点什么＋
   对比图路径。**不要贴长代码**。
3. lead 会看图、写"还差什么"的意见回来；你按意见开下一轮，直到 lead 说"过"。
4. 每轮结束把当前 `scene.src.js` 留在可构建、可跑通的状态（别留半成品）。

## 6. 一些经验（别重踩）

- 噪声/笔触尺度**必须用局部山高 h 做基准**，别用画幅宽 W：用 W 会让小岛被长划痕横穿。
- 全幅 `overlay` 自混合提对比很贵（+165ms）；`multiply` 纯色罩很便宜。
- `destination-out` 挖洞会真挖透明，要用 `fill('evenodd')` 的同 path。
- 逐椭圆画松树很慢 → 用 sprite（`scEntSprite` 已做缓存）或 `drawImage`。
- 机器负载抖动大，测速连跑 3~5 次取最小值。
- 太阳位置/半径：`SUN = {xp:62.1, yp:28.0, r:84}`（xp/yp 是百分比，`r` 是半径）。
- 世界坐标恒为 4096×1462；所有绘制都用世界坐标，外层 `setTransform(vw/W,0,0,vh/H,0,0)`。
