# P5 报告：`site/bg.webp` 矢量化复刻能做到多像

日期：2026-12-22 · 执行：lead（本仓库会话） · 依据：`docs/PLAN-breathing-code-background-v2.md` §2、§7（P5）
状态：**已实测，等用户/规划师拍板**——PLAN 给的三条硬指标（节点 ≤8000、SSIM ≥0.92、gz ≤400 KB）**无法同时满足**，需要用户选一条路。

## 一句话结论

一张 4096×1462 的写意山水（皴法、纸纹、墨点都是高频细节），矢量化后 **节点数** 与 **SSIM** 只能二选一：

| 档 | 节点 | 数据 | gzip | SSIM（全幅） | 眼睛看 |
|---|---|---|---|---|---|
| 原图位图 `bg.webp` | — | 854 KB | — | 1 | 原样 |
| `faithful`（vtracer cp=8） | 970,061 | 21.6 MB | 5.95 MB | **0.881** | 明显像，细节略发虚 |
| `balanced` | 230,347 | 4.55 MB | 887 KB | 0.709 | 还认得出，雁/舟/瀑没了 |
| `compact`（已生成在 `site/scene-data.js`） | 118,555 | 2.33 MB | 436 KB | 0.672 | 只剩山形与配色 |
| `minimal` | 66,805 | 1.32 MB | 246 KB | 0.644 | 大片色块 |
| 「≤8000 节点」档 | 7,904 | ~110 KB | ~40 KB | **0.55** | 不能看 |
| （参考）64 色量化**位图** | — | PNG 1.78 MB | — | 0.926 | 几乎原图 |

- **SSIM ≥0.92 从头到尾没达到过**：我们把节点加到 97 万、数据 21.6 MB，也只到 0.881。
- **gz ≤400 KB 档**能拿到的最高是 0.672（`compact` 436 KB，勉强算贴线；`minimal` 246 KB / 0.644）。
- 而 PLAN 的「≤8000 节点」档，实测 SSIM 0.55，画面上就是几块大色块。
- 另外一条反直觉的账：**压缩体积目标也破不了**——`bg.webp` 只占 854 KB，而「明显像」那档（0.881）要 gz 5.95 MB，是它的 7 倍。

对比图：`docs/assets/p5-replica-compare.jpg`（6 行：原图 / faithful / balanced / compact / minimal / 64 色量化位图上限）。

## 为什么 SSIM 上不去

1. SSIM 奖励高频细节（纸纹、皴擦、墨点、云雾边缘）。矢量化（vtracer/potrace）的每一步都在**合并细碎色区**——为了少节点必须 `filter_speckle`/`length_threshold` 调大，细碎纹理被并入大色块，SSIM 立刻掉。
2. 纯颜色量化（不动几何）也基本封顶：64 色 0.926、128 色 0.951（见下表）——就是说即便按 PLAN 的 24–32 色，位图上限也只有 0.898，**永远到不了 0.92**。
3. 自己写 `cv2.findContours` + 嵌套深度序渲染（不依赖 vtracer）在同等节点数下更差（86,312 节点 0.522 对 vtracer 80,721 节点 0.664），已放弃。

## 实测数据（可复现）

工具：`tools/vectorize/build_scene.py`（vtracer 1.0.0 + Pillow 12.3；SSIM 用 cairosvg 按 4096×1462 渲染后 `skimage.metrics.structural_similarity(channel_axis=2, data_range=255)` 与原图比）。
复现：`python3 tools/vectorize/build_scene.py --preset compact --stats`（单档约 3.5 分钟，机器 2 核；`--stats` 写 `tools/vectorize/stats.json`）。

### 1. 纯颜色量化上限（PIL MEDIANCUT，无抖动，全幅）

| 色数 | 16 | 24 | 32 | 48 | 64 | 96 | 128 |
|---|---|---|---|---|---|---|---|
| SSIM | 0.8677 | 0.8807 | 0.8984 | 0.9130 | **0.9261** | 0.9419 | 0.9512 |

### 2. vtracer 全幅扫描（输入 4096×1462）

| 配置 | 节点 | svg | gz | SSIM | SSIM@1024 |
|---|---|---|---|---|---|
| 默认（clustering=color-cluster, hierarchical=stacked, mode=spline, filter_speckle=4, length_threshold=4, max_iterations=10, color_precision=6…） | 706,785 | 16.6 MB | — | 0.8454 | 0.9062 |
| `faithful` 同上但 `color_precision=8` | 970,061 | 21.6 MB | 5.95 MB | 0.8810 | 0.9431 |
| `balanced` fs=64 lt=12 mi=2 cp=8 ld=8 | 230,347 | 4.55 MB | 887 KB | 0.7092 | 0.7425 |
| `compact` fs=128 lt=16 mi=2 cp=8 | 118,555 | 2.33 MB | 436 KB | 0.6719 | 0.6450 |
| `minimal` fs=256 lt=16 mi=2 cp=8 | 66,805 | 1.32 MB | 246 KB | 0.6439 | 0.5648 |
| fs=128 lt=16 mi=2 cp=6（不预量化直接喂 vtracer） | 80,721 | 1.5 MB | 284 KB | 0.6642 | 0.6275 |
| fs=64 lt=32 mi=2 mode=polygon path_precision=1 corner_threshold=120 | 157,666 | 726 KB | — | 0.6758 | 0.6987 |
| fs=32 lt=16 mi=2 | 213,850 | 4.25 MB | — | 0.7278 | 0.7696 |
| fs=16 lt=8 mi=4 | 325,049 | 6.8 MB | — | 0.7705 | 0.8336 |

半分辨率（2048×731，64 色 NEAREST 上采样后再矢量化）没更好：`hierarchical=cutout` + `layer_difference=2` + `color_precision=8` 是 364,998 节点 / SSIM@2048 0.8299。

### 3. 自研轮廓管线（参考，已放弃）

64 色量化 → `cv2.findContours(RETR_TREE)` 得 680,247 条轮廓 / 3,442,309 点（2.1 秒）；必须**按嵌套深度升序**填（按面积排序的画家算法会把洞糊死，SSIM 只 0.51–0.57）。无过滤时能到 0.9662（与量化图比，5.3 % 像素差），但那是 68 万条轮廓；按面积过滤到实用节点数后就塌了：面积≥1024 & eps 8 → 7,904 节点 / 0.5517；面积≥256 → 86,312 节点 / 0.5220。

## 三个选项（请选一条；选完我按它进 P6）

**A. 保真优先，放宽体积** —— `faithful` 档：97 万节点 / gz 5.95 MB / SSIM 0.881。
代价：数据比 `bg.webp` 大 7 倍，手机要解析近 100 万个命令 + 画 5.2 万条 path（本机没有浏览器，**首屏耗时测不了**，风险自担）；画面仍比位图发虚。要配「离屏预渲染 + 加载占位」才敢上线。

**B. 按现体积预算，接受 0.67 档** —— `compact`：11.9 万节点 / gz 436 KB / SSIM 0.672（已生成 `site/scene-data.js`）。
代价：细部（雁、舟、瀑布、皴纹、印章字）基本消失，只剩山形与配色；「像那张画」但不「还原」。可以把预算再放宽到 `balanced`（gz 887 KB / 0.709）——比现有 `bg.webp` 854 KB 略大。

**C. 放弃像素级复刻，改成程序化重绘（我更推荐）** —— 用 JS/Canvas 画山、水、云、树、舟、日、瀑、雁、鹿等**可动图层**（每类一个函数，参数即形状），再叠纸纹与墨晕。画面是「同一题材再创作」，不是原图的像素复制，SSIM 这个词对它不适用；但它天然支持 PLAN §3 的全部动态（云飘、水波、树摇、鹤飞、瀑落、鹿低头），体积只有几十 KB，也不会有 100 万节点的性能悬崖。
风险：要重新对构图（山几重、亭/桥/瀑/日的位置按 `docs/assets/bg-zone-overlay.png` 的坐标来），好看程度取决于画法，需要 1–2 轮目测迭代。

（D. 混合：`bg.webp` 作静态底图 + 代码动态叠加层——即现在这条路线的延长线。它不是「完全代码」，用户之前已明确否决，仅列出以免遗漏。）

## 我这边的建议

如果目标排序是「好看 + 全代码 + 有动态」，选 **C**；如果必须「像素级复刻」，选 **A** 但要接受 6 MB 数据和未知首屏耗时；**B** 只能算折中下限，看起来比现在差很多。

## 附：本次产物

| 文件 | 说明 |
|---|---|
| `tools/vectorize/build_scene.py` | 矢量化工具链：4 个 preset，输出 `site/scene-data.js`（`window.SCENE_DATA={w,h,paths:[[d,fill],…]}`，已按绘制顺序排好，无 transform/opacity），可打印节点数/体积/SSIM |
| `tools/vectorize/stats.json` | 三档实测统计（`compact`/`balanced`/`minimal`） |
| `site/scene-data.js` | `compact` 档产物，2.33 MB（gz 436 KB），**P6 用 `?bg=code` 才会加载**，默认路径不受影响 |
| `docs/assets/p5-replica-compare.jpg` | 六行对比图（原图 / faithful / balanced / compact / minimal / 64 色量化位图） |

依赖（本次用 pip 装的，未进仓库）：`vtracer==1.0.0`、`Pillow`、`numpy`、`scikit-image`、`cairosvg`（另需 `apt-get install -y libcairo2`）。
