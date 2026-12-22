# 交接提示词 ·「千里江山 · 新年题跋」H5

> 这份文档是给**接手项目的下一个 AI** 看的。把它连同整个压缩包一起交给对方，让对方先读完本文档再动手。
> 文档里的所有路径都相对于本压缩包根目录。

---

## 0. 你接手的是什么

一个 **2027 年元旦线上活动 H5**：「千里江山 · 新年题跋」。
页面是一幅横向水墨山水长卷，**用户每写一句新年愿，卷上就多出一件山水之物**（小舟 / 松树 / 小亭 / 石碑 / 江面题跋），留言越多，卷越长（满 72 条自动接一段"续纸"）。零点有金色潮汐仪式，卷尾有落款与「待春回」隐印，春节当天云雾散开露出山顶双鹿。

当前是 **v5（当前稳定版）**：4096×1462 高清底图，每段 72 条容量，纯前端、localStorage 模拟数据，接口已预留。
**你的任务**：在守住下面「红线」的前提下，接真实后端、做后续迭代或修 bug。**不要推倒重写。**

### 先做这三件事

1. 进入 `site/`，起本地服务：`python3.11 -m http.server 8099 --bind 127.0.0.1`，浏览器开 `http://127.0.0.1:8099/index.html`，用 **390×844 手机视口**看首屏（桌面 1280×800 也可看全卷）。
2. 读本文档第 4 节「红线」和第 6 节「代码地图」，再打开 `site/index.html`（约 98 KB，单文件）按关键词检索确认。
3. 动手之前，**先向用户确认本轮目标**（接后端 / 新功能 / 修 bug / 调视觉），并复述一遍你理解的约束，得到确认再改。

---

## 1. 一句话定位与用户场景

- **定位**：一卷会随留言生长的青绿山水长卷——「留言即画，一物一跋」。
- **面向谁**：普通手机用户，主要从微信里点开分享链接（所以必须移动端优先、单文件、加载快）。
- **核心目标**：让每个人在新年留下一句话，并愿意在卷上逛、赏、寻、转发；零点有一个共同在场的仪式。
- **文案基调**：古雅、克制，楷体竖排为主；不要现代网络用语、不要 emoji。

---

## 2. 交付物与包内文件

| 路径 | 是什么 | 你要不要动 |
|---|---|---|
| `site/index.html` | **当前交付主体**：全部 HTML/CSS/JS 在一个文件里（约 98 KB） | 要改就改它 |
| `site/bg.webp` | **唯一底图**：4096×1462（2.80:1），质量 q90，818 KB | 必须与 index.html 同目录，**不要改尺寸、不要换图**（除非用户明确要求重出） |
| `HANDOFF_PROMPT.md` | 本文档 | 不用动 |
| `README.md` | 包内文件速查 | 可更新 |
| `reference/candidates/` | v5 底图的生成候选与提示词：`A-expand-4096x1462.jpg` 是**最终选用的 A 图**；B / B2 是另两条路线；`compare-*.jpg` 是对比图；`prompt-A-outpaint.txt`、`prompt-B-remaster.txt` 是生图提示词 | 只读参考 |
| `reference/backup-v4/` | 上一版（底图 2172×724，容量 37 处/段）的完整可运行备份 + 原始底图 `bg-source-104865.png` | 回滚用，不要混用常量 |
| `reference/legacy/` | 最初起点的微信小程序「圣诞树留言箱」（zip，已废弃，仅存档） | 不要参考它的逻辑 |

**部署方式**：`site/` 里两个文件放同一目录、任意静态托管即可（用户之后会用自己的服务器）。不依赖任何构建工具、不依赖网络、不引用任何外部字体/图片/CSS/JS。

---

## 3. 产品完整规则（已定稿，不要重新发明）

### 3.1 页面结构与交互

- **首屏**：全屏 canvas 长卷（可横向拖动、双指缩放、滚轮/拖拽桌面端），顶部标题「千里江山 · 新年题跋」+ 副题「二〇二七元旦 · 留墨一卷」，底部 7 个按钮：
  `题跋`（写留言）/ `游山`（自动巡游、可停）/ `我的卷`（自己写过的列表，点击镜头飞过去并高亮）/ `落印`（拖一枚印到卷上任意留白处）/ `零点`（预览零点仪式，或倒计时）/ `声`（默认静音，古琴泛音+风声）/ `分享`（生成当前视口分享图 + 二维码）。
- **写留言**：从底部抽屉输入（最多 30 字，实际 `text` 字段截断 40 字），可选墨色（浓/淡/朱）、排版（竖排/五言/七言）、选印章（福/春/吉/岁/元 等，或手绘一枚自己的印）。提交后：toast「墨已入卷 · 化作山水一物」，元素以约 1.5 s 的生长动画出现（视口内才动效），附近飘雪。
- **点元素**：弹出题跋卡（标题如「题跋 · 小亭 / 题跋 · 江面」，含时间、作者、何印、正文），可「赏一枚『賞』印」（自己的留言不显示赏印按钮），可「和一首」（回复前人，生成 `chant`）。
- **落印**：拖动印章，松手落于卷面；**禁区内会被拒绝**并 toast「此处是留白 · 不宜落印」；夜间点击可点灯（窗火）。
- **寻宝**：卷上藏 3 处（山石、云隙、渔舟），点中弹出诗句提示，每天只能寻得一处（按天存 `KEY_T_YYYY-M-D`）。
- **我的卷**：列出本机写过/和过的留言，点击飞行并高亮该元素。
- **分享**：把**当前视口画面**按 1080 宽等比渲染成图（JPEG q0.92），盖一枚朱红二维码放四角之一（自动避开禁区、落款、隐印），弹窗展示长按保存。

### 3.2 视觉与材质（已定稿）

- 底色/纸色 `#F2DFBC`、`#EBD5AD`；墨色 `#2A241B`；朱砂 `#B4462E` / `#B0452F`；金 `#9A6A28` / 高亮金 `#FFD98A`。全部取自底图。
- 字体只用系统楷体栈：`"Kaiti SC","STKaiti","KaiTi","Songti SC","Noto Serif CJK SC",serif`。**不引入外链字体**（除非用户同意加自托管子集文件）。
- 新增元素**一律 canvas 程序化绘制**，不贴图、不切片底图。四类元素：小舟（乌篷、篷顶、船身、渔灯）、松树（曲干、层云松针）、小亭（飞檐翘角、柱、台基）、石碑（碑额、碑身、碑座）。色调、笔触、金线勾边都要与底图协调。
- 图标 favicon 是内联 SVG（朱印「跋」字），不要换成外链。

### 3.3 世界坐标与缩放（v5 关键数值）

| 常量 | 值 | 说明 |
|---|---|---|
| `W, H` | `4096, 1462` | 单段世界尺寸 = `bg.webp` 原始像素，**不放大** |
| `K` | `1.62` | 元素绘制缩放（4K 视距更远，略小于等比） |
| `KT` | `W/2172 ≈ 1.8858` | 题跋文字 / 题款等比缩放 |
| `fitScale()` | `view.h / H` | 铺满态缩放（390×844 手机约 0.577，此时整段高度正好铺满屏幕） |
| `maxScale()` | `fitScale() * 1.85` | 缩放上限（`MAX_ZOOM_FACTOR=1.85`），4K 底图下依然清晰 |
| `view.dpr` | `min(2, devicePixelRatio)` | 画布 DPR 上限 2 |
| 初始镜头 | `resizeStage(init)` | `cam.x = clamp(0.50*W - 视野宽/2, …)`，首屏落在卷面中部偏左，红日与雁阵在视野上方 |

### 3.4 禁区（绝不能落元素、落印、放二维码）

宽高百分比，只作用于原图段（`seg === 0`）：

| 名称 | x0–x1 (%) | y0–y1 (%) | 备注 |
|---|---|---|---|
| 红日 | 58.8–65.5 | 20.5–35.5 | 中心 `SUN = (62.1%, 28.0%)`，半径约 84 px，承载零点仪式 |
| 雁阵 | 40.2–54.2 | 25.2–35.2 | A 图新增的飞雁 |
| 白鹿 | 74.2–79.2 | 26.8–33.4 | **A 图山顶是"双白鹿"，不是（生肖三连）**；`RAM = (76.6%, 30.0%)`，云雾遮挡于此 |

> 历法彩蛋（用户已拍板）：元旦当天仍是**丙午马年**，农历新年从 **2027-02-06 春节** 开始，所以元旦仪式里不放生肖元素。A 图把白鹿换成了双白鹿，因此**春节彩蛋语义变为「云开鹿现」**：服务端春节切换常量（见 server.py，2027-02-06 北京时间）之后 `ramOpenT` 渐开，云雾上飘（`cy - open*76`）露出白鹿。全页 UI **不要出现「（生肖三连）」「生肖年」字样**；如需在春节加文案，用「云开鹿现 / 鹿鸣春回」一类，并先问用户。

### 3.5 容量与分配规则（「留言即画」）

- 类型由 `id` 的 FNV-1a 哈希 % 100 决定：`0–18` 小舟（19%）、`19–57` 松树（39%）、`58–67` 小亭（10%）、`68–99` 石碑（32%）。
- 顺位：全部留言按 `(time, id)` 升序排列，同类型第 k 条取该类型锚点池的第 k 个；**不能随机、不能重排**，同一份数据任何设备算出同一结果。
- 原图段锚点池 `POOL`：boat 12 + tree 20 + pav 6 + stele 18 = **56 个**（百分比坐标，池内顺序 = 分配顺序，前位留给种子留言）。
- 锚点用尽的类型 → 进入江面题跋格 `SLOTS`：**16 个**（世界坐标左上角，格 `SLOT_W=128, SLOT_H=106`，竖排文字 + 「賞」印 + 朱印）。
- **56 + 16 = 72 条/段**。满 72 条后自动进入下一段（`seg++`），池子与规则**同构循环**，即续纸段也是 72 条容量。
- 所有坐标都是按 A 图**逐点实测**标定的，**不要照搬 v4（2172 版）的任何百分比**。

### 3.6 续纸（拖尾）

- 每段续纸由 `makeTrailingPaper(seg)` 程序化绘制：纸纤维、水渍、远山三层、水纹、沙洲、水影、边缘做旧。段题「续纸其X」竖排在段左上 `(180, H*0.105)`。
- 段与段之间是**卷轴接缝**：纸缝线 + 跨缝的**骑缝章**（朱印「千里江山」，左右各画一半，`drawSeamSeal`，w=98 h=140）。接缝处不能有突兀色差。
- 只渲染视口附近的段：`getPaper/prunePapers` 按视口裁剪、卸载远处段。段数再多也不能卡死。
- 落款、「待春回」隐印属于**原图段（seg 0），不随续纸移动**，每隔 W 只出现一次在 `seg===0`。

### 3.7 雾岚、雪、夜火（氛围层，全部确定性/可裁剪）

- **雾岚**：每 10 条留言加 1 层，最多 5 层（`MIST_STEP=10, MIST_MAX=5`，`mistCount()`）。纹理 `buildFog()` 在离屏 1024×365 上生成：两条 fbm 噪声乘带状遮罩，**红日/雁阵/白鹿处置零**，左右 10% 边缘淡出（`a *= smooth01(fx/0.10)*smooth01((1-fx)/0.10)`）防止平铺竖缝。`drawMist` 多层不同速度横移。
- **雪**：新留言附近与寻宝点飘雪，落在禁区内要偏移到禁区外。
- **夜间窗火**：`lightsOn()` = 强制夜间（调试）或本地 18:00–06:00；`BASE_LIGHTS` 13 个光点（左大楼阁 6、江心小亭 2、桥边亭 4、原图渔舟 1），暖黄呼吸光晕，不计入容量。
- 春节点：白鹿云雾按 `SPRING_TS` 散开（见 3.4）。

### 3.8 零点仪式（2027-01-01 00:00 本地时间）

- 自动：`checkZeroAuto()` 在 `t0-10s ~ t0+4s` 窗口内自动 `startZero(false, backMs)`；结束后 `zeroDoneFlag=true`、`KEY_ZERO='1'` 持久化；刷新后若已完成则 `drawZeroMarks` 直接常驻（落款 + 隐印 + 文字变金 `isGold`）。
- 手动预览：底部「零点」或 `__ql.startZero('fast')`（约 9.2 s 走完全程，`tz>9.2` 结束）。
- 总时长约 9.2 s，时间轴要点（`tz` 秒）：
  - 0–0.6 压暗；墨丝螺旋聚向红日；倒计时字样
  - 1.2–4.75 一道金色「一」字横贯全屏（`strokeYiOn`/`makeYi`）
  - 3.0 起印落款（`drawLuokuan`，渐显 3.0–4.4）；`TIDE` 金色潮汐从红日处向外扩散（`tidePass`）
  - 4.4 文案切「二〇二七元旦 · 新元启卷，万象入画」
  - 4.7 镜头摇至卷尾（`zeroTargetCam`/`zeroCamAt`）；`reduceMotion` 时跳过动画直接到位
  - 5.6 起隐印「待春回」渐显（`drawDaichunhui`）
- **落款**（`drawLuokuan`，世界坐标）：`gx=4008, gy=1168, sp=29`；主字「二〇二七元旦」`600 32px`（5 字竖排）；小字「新元启卷，万象入画」`20px`、行距 `20.5`、`xi=gx-46`、起始 `yy=gy+7`；朱印「元」`drawSealBox(gx+15, gy+sp*5+5, 30)`；整体加了一层极淡纸色柔光 `shadowColor rgba(248,235,208,.85), blur 6`。此位置是扫描底图右下角局部方差选出的最净水面（块约 x 3952–4052 / y 1152–1348），**不要再挪回山坡**。
- **隐印**（`drawDaichunhui`）：`drawWaitSeal(ctx, 3916, 108, 104, a*0.76)`，竖排「待春回」细朱框，位于卷尾右上天际。
- 落款与隐印都常驻于 `seg===0`，且分享二维码会避让它们。

### 3.9 分享图

- `makeShare()`：新建 canvas，宽 1080，高 = `1080 * view.h / view.w`（390×844 时为 1080×2337）；`paintScene` 以同一镜头重绘整幅场景（含所有元素、落款、隐印、雾、雪关闭、`noPrune`）；`x.setTransform(1,0,0,1,0,0)` 后再贴二维码。
- 二维码内容目前是占位串 `'QIANLI-2027'`（`qrMatrix` 自写编码，无第三方库；已用 OpenCV 实测分享图能解出该串）。**上线时必须换成真实分享 URL**（或微信小程序码/公众号二维码，后者需外部图片资源，先问用户）。⚠️ `qrMatrix` 是 **version 2、字节模式、最长 17 字节**，超长会被静默截断（`text.length<17`），所以换成真实 URL 前**必须**先扩版本（V3/V4 容量、RS 块数、掩码、格式位）或改用成熟 QR 库内联进单文件，并重新扫码验证。
- 二维码尺寸 `cw*0.14`、外衬 `0.16`、边距 `0.03`；`qrCorner()` 依次尝试右下→左下→右上→左上，按世界坐标检查：原图段禁区、落款矩形（x 3935–4075 / y 1130–1375）、隐印矩形（x 3890–4045 / y 88–236）；续纸段无避让。

### 3.10 声音

- WebAudio 纯合成（`initAudio/pluck`），五声音阶泛音 + 风声，**默认静音**，底部「声」按钮开启（需用户手势解锁 AudioContext）。不要引入音频文件。

---

## 4. 红线（任何一条都不能破；要破必须先征得用户明确同意）

1. **结构**：`index.html` 单文件（HTML+CSS+JS 不拆分）+ 同目录 `bg.webp` 外链。**不引入外部框架、CDN、外链字体、外链图片**；底图**绝不 base64 内嵌**。
2. **底图**：`bg.webp` 是唯一底图、原始 4096×1462 **不放大不重采样**；**不得重绘、替换或局部修补山水**。若用户真要重出底图：必须重新生成→重新测禁区/锚点/题跋格/窗火/寻宝/落款落点→全量回归，并且先跟用户确认。
3. **新增元素必须 canvas 程序化绘制**、色调取自底图；不能从底图裁切贴片。
4. **文案**：标题「千里江山 · 新年题跋」；副题「二〇二七元旦 · 留墨一卷」；落款「二〇二七元旦 / 新元启卷，万象入画」+「元」印；卷尾「待春回」隐印。不要改动这些字。
5. **历法**：元旦是丙午马年；农历新年自 2027-02-06 春节开始；元旦仪式不出现生肖字样；A 图是双白鹿，春节是「云开鹿现」，**全页不要出现「（生肖三连）」「生肖年」**。
6. **容量与分配**：72 条/段（56 锚点 + 16 题跋格），按 `(time,id)` 排序 + 类型顺位确定性分配，满后自动续纸；改容量就要同步改 `POOL`/`SLOTS` 并重新实测坐标，且先问用户。
7. **禁区**（3.4 表）内不得落任何元素、印章、二维码；寻宝点、窗火、雾层也要避让。
8. **`Api` 契约不变**：对外仍是 `list() / create(letter) / praise(id, by) / stamps() / addStamp(s)`，**只换内部实现，不改方法名、参数与返回形状**；数据字段只做向后兼容扩展（旧 `praises` 归一为 `stamp`、缺省字段给默认值、`id` 为唯一键）。
9. **数据键**：localStorage 键名保持 `qianli_scroll_v2 / qianli_stamp_v2 / qianli_treasure_v2 / qianli_myseal_v2 / qianli_mine_v2 / qianli_zero_v2`（做后端时保留本地兜底/迁移）。
10. **性能**：移动端优先；只渲染视口附近的续纸段；元素绘制视口裁剪；常用 `requestAnimationFrame` 单循环；不要每帧重建雾纹理或离屏画布。
11. **可访问性/降级**：尊重 `prefers-reduced-motion`（生长动画直接完成、零点仪式跳过摇镜）；不支持 canvas / 图片加载失败时仍要能 `bgReady` 兜底不崩。
12. **不要删 `window.__ql` 调试接口**（自动化测试依赖它）；若要生产隐藏，加开关而不是删除。它包含：`letters/stamps/nSegs/sites/zeroDone/zeroState/cam` 只读属性，以及 `w2s,s2w,fitScale,focusOn,TREASURES,qrMatrix,startZero,toast,forceNight(v),fill(n),reset()`。
13. **不要改底部 7 按钮的 id**（`bWrite/bTour/bMine/bStamp/bZero/bSound/bShare`）和面板 id，测试脚本依赖。
14. **接口安全**：接后端后必须加内容审核（用户输入文本、作者名、自定义印章图片）、限频、防刷；**任何把密钥/审核绕过写进前端的做法都不允许**。

---

## 5. 当前状态（v5 已完成并验证）

- **底图**：用户从 3 张候选中选定 A（扩景重绘版，`gpt-image-2.6` 生成，4096×1462）；q90 WebP 818 KB。
- **重标定**：禁区 3 个、`SUN`、`RAM`、`POOL` 56 锚点、`SLOTS` 16 格、`TREASURES` 3 处、`BASE_LIGHTS` 13 点、雾岚遮罩、落款/隐印落点、雪、寻宝、夜间、分享避让，全部按 A 图实测。
- **v5 相对 v4 的差异**：容量 37→72 条/段；元素绘制 ×1.62、题跋 ×1.886；续纸纸纹/远山/沙洲/水影/接缝章等比放大；修复了雾岚纹理平铺右缘的竖直硬缝；落款移至右下最净水面并加柔光。
- **v5 回归已通过**（Playwright headless Chromium，390×844 dsf 2 为主，另测 1280×800 与 reduced-motion）：
  - 首屏/六机位/桌面首屏观感正常，无 pageerror/console error；
  - 写字第 17 条落 seg0 小舟（toast「墨已入卷 · 化作山水一物」）；点小亭出题跋卡；赏印 2→3；我的卷可飞；寻宝云隙正常；红日落印被拒（stamps 不增）、水面落印成功；
  - `fill(30)` → 46 条 1 段；`fill(60)` → 106 条 2 段；`fill(71)` → 87 条 2 段；续纸段纸纹、远山、沙洲、小舟、松树、碑、题跋格在位；跨缝骑缝章拼合完整；段题「续纸其X」正确；
  - 零点 fast：墨丝→「一」→金色潮汐→摇至卷尾→落款+隐印常驻，无报错；
  - 分享图 1080×2337：二维码在角落避让（含落款视图自动换到左下），无竖带；
  - 夜间灯火：左楼阁、江心亭、桥边亭、渔舟均亮；白鹿云雾自然；春节散雾逻辑沿用（未在真实日期触发过，仅代码路径核对）。
- **性能参考**：headless 单帧 16 条约 17 ms、76–87 条约 33 ms；真机待用户实测。
- **已知小瑕疵（不阻塞）**：高密度时少数元素/题跋格视觉上相邻较近（如小亭与石碑）；落款位于浅色水面，柔光仅在松石边缘才明显；分享图里 `focusOn` 的当前视口高度较长（1080×2337）时二维码相对显小（可调 `0.14` 系数）。

---

## 6. 代码地图（在 `site/index.html` 内按关键词检索；行号会随改动漂移）

| 模块 | 关键常量 / 函数 | 说明 |
|---|---|---|
| 样式与 DOM | `#stage #top #bar #sheet #pop #mine #share #zero #toast #poem` | 顶部标题、底部 7 按钮、写留言抽屉、题跋卡、我的卷、分享弹窗、零点全屏层、toast、寻宝诗句 |
| 基础工具 | `hash1/vnoise/fbm/mkRng/clamp/smooth01/roundRect/fmtTime/cnNum` | 噪声、随机、格式化 |
| 世界常量 | `W,H,K,KT,MIST_STEP,MIST_MAX,MAX_ZOOM_FACTOR,FORBID,SUN,RAM,SPRING_TS,POOL,SLOTS,SLOT_W,SLOT_H,TREASURES,BASE_LIGHTS` | 见第 3 节与第 12 节 |
| 数据层 | `SEED`(16 条种子)、`normalize`、`Api`、`KEY_*`、`recomputeLayout`、`computeLayout`、`typeOf` | 见第 5 节；种子时间固定 2026-12-20~21 |
| 布局 | `kindOfSite/siteRect/inForbidden` | 题跋格/锚点判定、禁区判定 |
| 镜头与画布 | `resizeStage/fitScale/maxScale/maxCamX/maxCamY/clampCam/w2s/s2w/zoomAt/focusOn` | 相机模型：`cam={x,y,scale}`，世界→屏幕 `(wx-cam.x)*cam.scale` |
| 续纸 | `papers/getPaper/prunePapers/makeTrailingPaper` | 每段纸张离屏缓存；视口外卸载 |
| 原图氛围 | `drawSunGlow`(日晕 `r=SUN.r*2.35+pulse*22`)、`buildFog/drawMist`、`drawRamCloud`、`drawSeamSeal`、`drawWaitSeal`、`drawLuokuan`、`drawDaichunhui`、`drawZeroMarks`、`lightsOn/drawGlow/drawLights` | 日晕、雾岚、白鹿云雾、骑缝章、隐印、落款、窗火 |
| 元素 | `drawBoat/drawTree/drawPav/drawStele`（含各自的 `*_S` 笔画样条与 `*_D` 总长）、`drawElement`、`drawLetterSeals`、`drawTextLetter`、`drawGrowFx`、`growP`、`drawHighlight` | 程序化绘制；`drawElement` 内 `translate(s.x,s.y); scale(K,K)`；题跋字号 `11.5*KT / 7.4*KT` |
| 印章与落印 | `drawSealBox/drawSealMark/drawStamps/drawGhostStamp/placeStampAt`、`stampDrag` | 落印边界 `wp.y<34||>H-34||lx<40||>W-40`，印 56 px；手绘印走 `#sealC` 画布 |
| 粒子 | `snow/addSnowNear/drawSnow` | 近处飘雪 |
| 场景合成 | `paintScene(ctx,cam,w,h,now,dpr,opts)`、`drawSegment` | `opts.noSnow/noPrune/noMarks/bg` 供分享图复用 |
| 交互 | `ptrs/drag/pinch/tour`、`zoomAt`（捏合与 `ctrl+wheel` 缩放）、`pointerEnd/handleTap/hitLetter/hitTreasure`、`openPop/closePop/closeAllPanels`、`openSheet/closeSheet`、`saveMine`、`tickTour/tryTreasure` | 拖动 / 双指或滚轮缩放 / 巡游 / 点击命中元素或寻宝点 |
| 留言面板 | `sheetMode/chosenInk/chosenLayout/chosenSeal/useCustomSeal`、`#bSubmit`、`#bDrawSeal` | 提交走 `Api.create` |
| 声音 | `soundOn/actx/windGain/PENTA/initAudio/pluck` | WebAudio 合成，默认静音 |
| 二维码/分享 | `qrMatrix/drawQR/qrCorner/makeShare` | 自写 QR：version 2（25×25）、字节模式、GF(256) Reed-Solomon、固定掩码/格式位；**仅支持 ≤17 字节**，内容占位串 `QIANLI-2027` |
| 零点 | `zeroState/zLerp/zEase/zProj/zeroTargetCam/zeroCamAt/startZero/endZero/drawZeroBase/strokeYiOn/makeYi/zeroLoop/drawZeroCountdown/drawZeroScene/checkZeroAuto` | 见 3.8 |
| 调试 | `window.__ql` | 见红线 12 |

---

## 7. 数据模型与 Api 契约

**留言（Letter）对象**（`normalize` 会补齐缺省）：

```js
{
  id: 's01' | 'L...' | UUID,        // 唯一键；类型由 id 的 FNV-1a 哈希决定
  text: '新元启卷，山河无恙',        // ≤40 字（UI 限 30 字）
  seal: '福'|'春'|'吉'|'岁'|'元'|…,  // 印章字
  ink: 'dark'|'light'|'red',        // 墨色
  layout: 'vertical'|'wuyan'|'qiyan', // 竖排 / 五言 / 七言
  author: '过客',                    // 昵称；用户本人 = '我'
  time: 1766…,                      // 毫秒时间戳（决定顺位）
  stamp: [{by:'过客', char:'賞', t:1766…}], // 赏印；旧字段 praises 自动归并
  chant: { replyTo:'s03', seq:1 } | null    // 和诗：回复哪条、第几和
}
```

**落印（Stamp）对象**：`{ x, y, seg, char, custom? , t }`（`stamps()` 返回数组，`addStamp(s)` 追加）。

**`Api` 五方法（必须保持形状）**：

| 方法 | 现在（localStorage） | 返回 | 接后端后要求 |
|---|---|---|---|
| `async list()` | 读 `KEY_L`，空则写入 `SEED`（16 条），`normalize` 后存 `lettersList` | `Promise<Letter[]>` | 拉全量或增量；必须返回同样字段；`time` 用服务器时间或客户端时间统一时区 |
| `async create(letter)` | `normalize` → push → 写 `KEY_L` | `Promise<Letter>`（含服务器生成的 `id`） | 服务器生成/校验 `id`（UUID），**幂等**（客户端带 `clientToken` 防重复提交）；返回落定后的 Letter |
| `async praise(id, by)` | 找到留言 push `{by,char:'賞',t}` → 写回 | `Promise<Letter|null>` | 去重（同一 `by` 多次允许多枚？现逻辑允许多枚，需问用户）/ 限频；返回更新后 Letter |
| `async stamps()` | 读 `KEY_S` | `Promise<Stamp[]>` | 全量或按段拉 |
| `addStamp(s)` | push → 写 `KEY_S` | `Stamp`（同步返回） | 返回 `Promise<Stamp>` 也可，调用处已 `await` 或不依赖返回值，保持同步/异步兼容即可 |

**当前 localStorage 键**：`qianli_scroll_v2`（留言）、`qianli_stamp_v2`（落印）、`qianli_treasure_v2_YYYY-M-D`（每日寻宝）、`qianli_myseal_v2`（我的手绘印）、`qianli_mine_v2`（我的留言 id，最多 80）、`qianli_zero_v2`（零点是否已完成）。

**接后端的最小改动建议**：只改 `Api` 五个方法内部为 `fetch`；`recomputeLayout`、绘制、UI 全部不动。需要新增的只有：轮询/SSE 拉新留言（`list` 增量）、提交中状态、失败重试与 toast。**不要**为了后端改动 `computeLayout` 的确定性。

---

## 8. 已知限制 / 技术债（如实转告用户，别隐瞒）

| 级别 | 事项 | 说明与建议 |
|---|---|---|
| P0 | **仅本地存储**：每台设备看到的是各自的卷 | 这是当前最大的限制。要「所有人看到同一幅卷」，必须接后端（见第 7 节）。用户已有自己的服务器计划，只是还没给。 |
| P0 | **无内容安全审核** | 用户可输入 30 字文本与昵称、手绘印章。接后端必须接入文本审核（如微信内容安全 API / 阿里云绿网 / 腾讯云 TMS）+ 图片审核 + 敏感词 + 限频 + 举报/下架。前端不做安全承诺。 |
| P0 | **并发与幂等** | 多人同时留言/赏印/落印时，localStorage 的 push 无锁；后端需事务或原子自增，客户端需幂等键，重试不重复。 |
| P1 | **二维码是占位串 + 容量限制** | 当前内容 `QIANLI-2027`（OpenCV 实测可解码，version 2），但生成器**只支持 ≤17 字节**，真实 URL 必然超长且会被静默截断。换 URL 前先升级 `qrMatrix` 到 V3/V4 或内联成熟 QR 库（需用户同意把库放进单文件），并用手机/解码器复验。 |
| P1 | **无社交分享 meta** | 缺 `og:title/og:description/og:image`、微信分享卡片配置（需公众号 JS-SDK + 后端签名）；目前分享靠生成图片长按保存。 |
| P1 | **字体依赖系统楷体** | iOS 有 Kaiti SC 较好；部分 Android/桌面回退宋体或 Noto Serif，字形气质略变。统一需自托管字体子集（额外文件，先问用户）。 |
| P1 | **真机性能未实测** | 仅 headless 跑过（满段单帧 ~33 ms）；需在低端 Android 上实测，必要时降低 DPR 上限、减少雾层离屏尺寸、改为分段缓存。 |
| P2 | **零点只按设备本地时间** | 用户在不同时区或手机时间不准时体验不一致；实际活动人群在国内问题不大；若需统一，改用服务器时间（`Date.now` 校准偏移即可）。 |
| P2 | **春节散雾路径未在真实日期触发** | 仅核对代码路径与 `SPRING_TS` 计算；上线前可在控制台临时改 `SPRING_TS` 或 mock 时间验证「云开鹿现」观感。 |
| P2 | **落款/隐印字体与底图融合** | 系统楷体 32 px 落款在 4K 下偏"字体感"，柔光略平；如需更"题在纸上"的墨韵，可考虑做细笔画变化（不要换图的风格）。 |
| P2 | **`__ql.fill` 仅调试用** | 生产保留没问题，但注意 `fill` 会直接写 localStorage，可用于演示灌数据。 |

---

## 9. 建议的下一步 Backlog（按优先级）

- **P0 · 接真实后端**（用户已说"服务器先放着，之后用自己的服务器"——现在可能已就绪，先问）：
  1. 设计接口（建议 `GET /api/letters?since=`、`POST /api/letters`、`POST /api/letters/:id/praise`、`GET /api/stamps?since=`、`POST /api/stamps`），字段与第 7 节完全一致；
  2. 文本审核（提交前审或先发后审 + 下架标记 `hidden`，前端跳过隐藏项但保留顺位以免乱位——**注意隐藏后是否重排要问用户**）；
  3. 幂等键、限频（IP + 设备指纹）、并发落印冲突（同格只留一枚/后者覆盖，问用户）；
  4. 增量同步（SSE/WebSocket 或 5–10 s 轮询 `since`），新留言到达时若在视口内播放生长动画；
  5. 数据迁移：首次加载把本地 `qianli_*` 数据可选上传（或直接忽略）。
- **P1 · 上线合规**：中国大陆服务器需 ICP 备案、HTTPS；隐私政策（收集昵称/文本/设备信息）；未成年人保护声明；内容审核留痕；敏感活动需自查。
- **P1 · 分享**：真实 URL/小程序码进二维码；og 卡片；分享图加水印/活动名；分享来源参数。
- **P2 · 体验**：零点真机走查（音频、性能）、春节「云开鹿现」文案（先问用户）、首屏 loading 进度（bg.webp 818 KB，弱网需占位）、横屏/平板/桌面优化（目前竖屏优先，桌面已可用但非主打）、高密度时元素避让微调。
- **P2 · 运营与数据**：简单埋点（打开、留言、赏印、分享、寻宝、回访）上报后端；后台看每日留言数、参与人数；v2 迭代基于数据。
- **P3 · 内容**：可选的「今日题跋精选」/「和诗榜」等，需后端且不要破坏卷面容量规则。

---

## 10. 图像资产与生图 API（仅当用户要求重新生成图片时用）

- 服务：`<生图 API 地址，用户私下提供>`（OpenAI 兼容）；此 key 来自用户，**余额只够生图、用户明示不用担心泄露**，但请勿滥用：
  `<redacted-api-key>`
- 可用模型（该 key 实测 `/v1/models` 只有 7 个 `gpt-image-*`）：`gpt-image-2`、`gpt-image-2.5(-flare/-sunburst)`、`gpt-image-2.6(-flare/-sunburst)`。**推荐 `gpt-image-2.6-sunburst`**（亭台、桥栏、金线、云雾最细）或 `gpt-image-2.6`（红日更饱满）。价格/模型页上的 Seedream、Z-Image 此 key 不可用。
- 用法：`POST /v1/images/edits`（multipart：`image` 底图 + `prompt` + `model` + `size` + `n` + `quality=high`）或 `/v1/images/generations`。v5 的 A 图由 `candA` 用 `gpt-image-2.6` 按 `reference/candidates/prompt-A-outpaint.txt`（扩景重绘，中心保留、两侧 512 px 补画）生成出 4096×1462。
- 提示词与候选对比都在 `reference/candidates/`。**如果重出底图**：记住这是牵一发动全身的事——必须重新实测禁区/锚点/题跋格/窗火/寻宝/落款落点并全量回归，成本高；优先建议用户保留 A 图。

---

## 11. 本地运行与测试方法

```bash
cd site
python3.11 -m http.server 8099 --bind 127.0.0.1
# 浏览器：http://127.0.0.1:8099/index.html（390×844 视口 / dpr 2）
```

- Playwright（环境已装，Chromium 在 `/usr/bin/chromium`，`--no-sandbox`）：

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, executable_path='/usr/bin/chromium', args=['--no-sandbox'])
    ctx = b.new_context(viewport={'width':390,'height':844}, device_scale_factor=2)
    pg = ctx.new_page()
    pg.on('pageerror', lambda e: print('PAGEERROR', e))
    pg.goto('http://127.0.0.1:8099/index.html', wait_until='load'); pg.wait_for_timeout(2500)
    ev = pg.evaluate
    print(ev("({bgReady,bg:!!bgReady,nSegs:__ql.nSegs,cam})"))
    ev("__ql.fill(60)")                       # 灌 60 条演示数据（+16 种子=76 → 2 段）
    ev("__ql.focusOn(4096-160,1462*0.40,1)")  # 看接缝骑缝章
    pg.screenshot(path='seam.png', timeout=120000)
    ev("__ql.startZero('fast')"); pg.wait_for_timeout(11500)  # 零点预览（9.2s）
    ev("__ql.forceNight(true)")               # 强制夜间窗火
    ev("__ql.focusOn(99999,1100,1)")          # 卷尾右端（看落款/隐印）
    b.close()
```

- **注意**：满段（76+ 条、5 层雾）时 `page.screenshot` 花屏/很慢，`timeout` 要给 `120000`；这不代表页面卡（`requestAnimationFrame` 单帧仍 ~33 ms）。截图前可先 `pg.wait_for_timeout(400~600)` 让镜头稳。
- 常用验收点：`__ql.reset()` 重置数据；`__ql.fill(n)` 灌数据；`__ql.toast` 断言提示；`__ql.qrMatrix('QIANLI-2027')` 检查二维码矩阵；`__ql.TREASURES` 取寻宝点坐标；`__ql.focusOn(wx,wy,zoomFactor)` 切镜头（会被相机边界 clamp，坐标别超界）。
- 测试完记得停掉本地服务（`kill` 对应 PID 或 `TaskStop`）。

---

## 12. 关键常量速查（v5，按 A 图实测）

```
W, H                 = 4096, 1462
K, KT                = 1.62, 4096/2172 ≈ 1.8858
MIST_STEP, MIST_MAX  = 10, 5
MAX_ZOOM_FACTOR      = 1.85
view.dpr             = min(2, devicePixelRatio)
FORBID               = 红日 58.8–65.5 / 20.5–35.5；雁阵 40.2–54.2 / 25.2–35.2；白鹿 74.2–79.2 / 26.8–33.4（均为 %）
SUN                  = (62.1%, 28.0%), r = 84 px；日晕 r = SUN.r*2.35 + pulse*22
RAM                  = (76.6%, 30.0%)；SPRING_TS = 2027-02-06 00:00（本地）
POOL                 = boat 12 + tree 20 + pav 6 + stele 18 = 56（百分比，顺序即分配序）
SLOTS                = 16 个（世界坐标左上角）：
  [1687,769],[1991,768],[2179,945],[2552,950],[1667,1073],
  [164,1319],[332,1319],[500,1319],[668,1319],[836,1319],
  [2007,1298],[2146,1298],[2318,1298],[3056,1298],[3228,1298],[3400,1298]
SLOT_W, SLOT_H       = 128, 106
TREASURES            = 山石 (0.228W, 0.700H)、云隙 (0.565W, 0.455H)、渔舟 (0.466W, 0.693H)；命中半径 ≈ 56/scale + 15
BASE_LIGHTS          = 左大楼阁 6 点（22.3–24.2%, 42.2 / 44.3, r 40–44）、江心亭 2 点（33.95/34.45%, 42.0, r 26）、
                       桥边亭 4 点（62.9/63.7%, 58.3 与 62.8/63.8%, 59.9, r 30–32）、渔舟 1 点（47.0%, 69.1%, r 22）
落款 drawLuokuan     = gx 4008, gy 1168, sp 29；主字 600 32px；小字 20px/行距 20.5/xi gx-46/起始 gy+7；印「元」30px @ (gx+15, gy+sp*5+5)
隐印 drawDaichunhui  = drawWaitSeal(3916, 108, 104, a*0.76)
骑缝章 drawSeamSeal  = w 98, h 140，字 43px，纸缝宽 4.0，高 h+18，左右各半，跨缝拼合
落印 placeStampAt    = 印 56 px（lx-28, st.y-28）；边界 wp.y<34 或 >H-34 或 lx<40 或 >W-40 拒绝
分享二维码           = cw 1080；qs=0.14cw、bk=0.16qs、pad=0.03cw；内容占位 'QIANLI-2027'（QR version 2，≤17 字节，已实测可解码）
避让矩形（世界）      = 禁区（FORBID）、落款 x 3935–4075 / y 1130–1375、隐印 x 3890–4045 / y 88–236
续纸题字             = (180, H*0.105)，40px，行距 47，红印 42px，「续纸其X」；段底沙洲/远山/水纹见 makeTrailingPaper
零点                 = startZero(preview, backMs)，总 ~9.2s；自动窗口 [t0-10s, t0+4s]；落款 3.0s 起显，隐印 5.6s 起显
```

---

## 13. 反模式清单（看到就停下来）

- ❌ 把 `bg.webp` 转 base64 塞进 HTML；❌ 换 4096 以下或放大过的底图；❌ 用 CSS `background-image` 放大底图。
- ❌ 用 React/Vue/Three.js/任何 CDN；❌ 引外链字体；❌ 把 CSS/JS 拆成多文件部署（交付契约就是单 HTML + bg.webp）。
- ❌ 照搬 v4（`reference/backup-v4/`）的坐标、`K`、容量 37；❌ 把旧 2172 规格的 `bg.webp` 覆盖回去。
- ❌ 随机分配元素/每次刷新位置变；❌ 改动 `computeLayout` 的排序规则；❌ 满 72 条后不续纸或续纸段容量不同。
- ❌ 在禁区里放元素、落印、寻宝点、二维码；❌ 把落款挪回松石山坡；❌ 把隐印挪到雾里/压住红日。
- ❌ 改 `Api` 方法名/返回形状；❌ 删除 `SEED`；❌ 把 `praise` 改成只允许一次（除非用户确认）。
- ❌ 出现「圣诞」「圣诞树」「（生肖三连）」「生肖年」字样或任何圣诞元素（这是从圣诞小程序改过来的项目，旧 zip 在 `reference/legacy/`，**只存档，不要用**）。
- ❌ 重新定义标题/副题/落款文案；❌ 添加弹窗广告、登录墙、强授权。
- ❌ 把生图 API key 写进 `index.html` 或任何前端代码。

---

## 14. 和这位用户协作的注意点（前人经验，能省你很多来回）

- 用户中文沟通、偏好直接：先给结论 + 方案二选一（A/B 对比），别长篇铺陈；每次只问最关键的 1 个问题。
- 用户**已经拍板、不要再问**的事：载体（山水长卷，不是树）、落款文案、历法处理（元旦不放生肖元素）、独立 H5 单页、单文件 + `bg.webp` 外链、底图选 A（扩景高清版）、容量扩到 72 条/段、接口形状（五方法）。
- 用户很在意「观感」：改了视觉/位置一定要**截图自查**（390×844 手机视口 + 必要时放大 1.6–2 倍看局部）再交付；分享图、夜间、零点、卷尾各看一遍。
- 交付时要说清三件事：**改了什么 / 验证了什么 / 还欠什么**；并给一句明确的下一步建议（例如"先在手机上把 72 条写满看续纸，再告诉我接后端"）。
- 每次动到底图、容量、锚点、文案这类牵一发动全身的东西，先问再动；动完必须回归第 8 节的验收点。
- 如果改动涉及 `Api` 或数据结构，**保持旧数据可读**（`normalize` 兜底），并在交付说明里写清楚字段变化。

---

## 15. 附：项目档案卡（可直接沿用/更新）

```
📋 项目档案 ·「千里江山 · 新年题跋」
- 定位：2027 元旦线上留言长卷 H5，留言即画（舟/松/亭/碑/题跋），零点金色潮汐，卷尾落款 + 待春回
- 平台选型：独立 H5 单页（移动端优先），单文件 index.html + 同目录 bg.webp 外链
- 技术栈：原生 HTML/CSS/JS + Canvas 2D + 自写 QR + WebAudio 合成；无框架、无外链资源；数据 Api 五方法（当前 localStorage）
- 当前阶段：v5 前端稳定版已交付；下一步建议接真实后端（用户自备服务器）
- 已完成产出：v5 index.html（98KB）、bg.webp（4096×1462 q90 818KB）、候选图与提示词（candidates/）、v4 备份、最初小程序存档
- 下一步计划：P0 接后端 + 审核 + 并发；P1 合规/分享；P2 真机性能与春节「云开鹿现」走查
- 架构决策摘要：选 A 图（扩景重绘，gpt-image-2.6）而非 B（重绘修复），因构图更完整且用户选定；底图不内嵌、原始尺寸不放大；
  元素用 K=1.62 缩放避免 4K 视距过远；题跋 KT≈1.886；容量 72 条/段靠 56 锚点 + 16 题跋格，满后续纸同构循环；
  Api 保持五方法形状，后端只换内部实现。
- 里程碑：v4（2172×724，37 条/段）→ v5（4096×1462，72 条/段，2026-12-22）→ v6 后端接入（待定）
- 技术债：见本文档第 8 节
```

**交接完毕。** 请先完成第 0 节「先做这三件事」，再开始你的工作。
