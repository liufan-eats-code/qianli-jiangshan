# 千里江山 · 新年题跋

2027 元旦线上留言长卷 H5。单文件 `site/index.html` + 同目录 `site/bg.webp`，原生 HTML/CSS/JS + Canvas 2D，无框架、无 CDN、无外链资源。

## 当前状态（2026-12-22）

- 前端 `site/index.html` 单文件，`Api` 五方法形状不变，数据已切服务端；localStorage 只存设备标识与本地偏好，服务端不可达时明确报错，不静默回退本地数据。
- 底图已高清化并经用户批准替换（gpt-image-2.6 edits，4096×1462，WebP q90 约 854 KB）。`site/bg.webp` 已随仓库一并上传。
- **模型已调整（2026-12-22）**：不再所有人共用一幅卷。每人拥有一幅自己摆放的卷（`/?s=scrollId`），卷主拖动/隐藏/删除/开关留言/生成海报，访客只能查看、留言（每日每卷 ≤3 条、≤30 字、审核后显示）、赏印、唱和。详见 `docs/DESIGN-per-owner-scroll.md`。
- 身份方式已定（2026-12-22）：**C 匿名设备标识**。第二阶段代码已完成：`server/server.py`（零依赖 Python + SQLite，同时托管前端）+ 前端接入服务端 Api。运行 `python3 server/server.py` 打开 `/` 即进入自己的卷；接口回归 `python3 tests/test_api.py`。详见 `server/README.md`。
- 已实现：每人一卷、访客留言（30 字/每日 3 条/审核后显示/唱和计入）、卷主拖动摆放（pos 落库、红日/雁阵/白鹿/题款禁区 + 类型落点校验）、隐藏/删除、留言开关、赏印开关、落印、我留过的卷、零点潮汐按卷按访客只播一次、分享海报二维码编码真实卷链接（QR 版本 1–8，解码验证）。
- 意象定制（2026-12-22，按 `docs/PLAN-sprite-customization.md` 的元旦前 MVP）：落点判定前后端统一（`landingOk` / `landing_ok`：边界、天空、禁区位、固定物、陆水区域、间距），题款左上与右下都禁；手势改为**长按 350ms 拎起 → 拖动（绿/红判定框）→ 松手校验落位**，点已摆放的意象可「归位」（`/pos` `reset=true`）；`letters` 扩展 `sprite_id / scale / rotation`，预留 `site/sprites/<id>.png` 外部素材，缺图时画占位框（程序化旧绘制不变）；卷主可 `POST /letters` `kind=sprite` 创建自留意象（访客 404）。18 件素材已入库并生效（`site/sprites/`，512×512、单件 ≤60 KB、合计 856 KB，缺图回落占位框；测试有素材预算断言）；双指缩放元素、同屏 40 件降级、自留意象前端入口、`SPRITES=0` 开关仍待做，详见 `docs/AI-PLANNER-HANDOVER.md`。
- 恢复码（2026-12-22 纳入 MVP）：建卷生成 20 位去易混字符恢复码，只展示一次，服务端只存加盐哈希；找回绑定新设备、旧设备降访客、旧码轮换失效；找回按 IP+设备限频每小时 5 次。访客调用他人卷卷主接口统一 404。
- 底图意象自由搭建（2026-12-22，`docs/PLAN-breathing-code-background-v2.md` §4.4 服务端先行）：新表 `scene_entities`，`GET /api/scrolls/:id` 附带 `scene`，卷主 `POST .../scene/:entityId` 存位/归位、`POST .../scene/reset-all` 全重置，访客 404；前端拖动接入待 P8。
- 代码背景 P5 实测（2026-12-22）：`bg.webp` 矢量化复刻的**三条硬指标不能同时满足**（≤8000 节点档 SSIM 0.55；gz ≤400 KB 档最好 0.672；放开到 97 万节点 / 21.6 MB 也只到 0.881，`SSIM ≥0.92` 达不到）。产物 `tools/vectorize/build_scene.py`、`tools/vectorize/stats.json`、`site/scene-data.js`（compact 档 2.33 MB / gz 436 KB，仅 `?bg=code` 时加载，默认路径不受影响）、`docs/REPORT-p5-replica.md` + `docs/assets/p5-replica-compare.jpg`。用户 2026-12-23 选 **C 程序化重绘**（v2 的节点/体积/SSIM 指标全部作废，唯一标准是「手机上第一眼好看、第一分钟玩得顺」）。
- 代码重绘底图 P6（2026-12-23，进行中）：`site/scene-bg.js`（40 KB，纯 Canvas 2D，无图片/外链/`Math.random`，同输入逐像素一致），源码 `tools/scene/scene.src.js` 经 `tools/scene/build_scene_bg.py` 打包。**结构已拆成「静态层 + 实体层」**：`window.QL_SCENE = {W,H,drawStatic(ctx),drawEntities(ctx,t),render(ctx,vw,vh),entities()}`——山体/江面/天空/纸纹整幅烘一次（走 `drawStatic`），110 个实体（红日、6 条云雾带、4 只飞鹤、2 条瀑布、拱桥、山亭、3 丛红梅、红叶树、渔舟、90 棵松）各自烘成离屏 sprite，逐帧只 `drawImage`（node 实测整幅实体层 0.6 ms/帧，为 P7 动态预留）。**铺满修复**：底图改按 `codeBgWant()` 烘到 1024–4096（竖屏即 4096 全幅），不再随屏幕宽缩放，竖屏也能铺满且不发虚（`<html data-bg-w>` 可查）；窗口变化超过 22% 时 `maybeRebuildCodeBg()` 重烘。**默认底图已切成代码重绘**（2026-12-23 用户要求，不用加参数）：启动即离屏预渲染后替换 `bgImg`，异常（或 `scene-bg.js` 未加载）自动回退 `bg.webp`；排查时 `?bg=img` 强制回原图，`window.__ql.bgMode / bgMs` 查模式与耗时。当前画面：天空云气、红日、6 层 20+ 座山（皴擦/苔点/松树/苔点）、云雾带、水面反光与倒影、4 只飞鹤、渔舟、双瀑布、亭、三拱桥、红梅、红叶树；已按原图加深山色、提亮天空、白雾加厚，中段补两组带松小岛、缩小渔舟与红叶树；美术第三轮（e4668a4）加峭壁台地 + 尖峰山脊（`scRidge` 的 `cliff`/`sharp`，尖峰后做去毛刺平滑）、岩面折面块体、皴擦加重、梅花改朱点、松缩小压黑、石绿降饱和、雾改暖白。**已知不足**：细节密度仍不及原图（山形偏圆丘、无峭壁折面），亭桥舟鹤仍偏图标感、白鹿未画。待办：P7 真实动态（云/树/舟/鹤/瀑布/鹿）、P8 意象拖动+双指缩放、P9 性能降级与真机验收。详见 `docs/PLAN-P6-procedural-scene.md`。
- 代码重绘底图 P6b 动态（2026-12-23，已交）：`QL_SCENE` 新增 `setAnim({seed,env,reduce,fix})`，`drawEntities(ctx,t,o)` 改为**逐帧活绘制**（不再烘焙成静态）：① 云雾 3 层飘浮（240/160/100s 轮回）；② 江面水光横移 + 波纹生灭（11s）；③ 4 只飞鹤横越移出右缘循环、0.9s 扇翅、队形微变形；④ 59 棵松/梅风摇（上下两段错相 + 20–40s 阵风包络、4.2–6.8s 摆动）；⑤ 渔舟 96–140s 一轮（行 60% 渐远渐淡 / 隐 15% / 停 10% / 生 15% + 尾迹灯闪）；⑥ 2 条瀑布水帘 11 条滚动 + 2.4s 水花环；⑦ 白鹿 26–50s 偶低头 3s。实体处把静态缓存「抹平」：松/梅按贴片不透明内核缩进、四边 10% 羽化（`scAnimPrep` 三级模糊，不留主体形），鹤外扩 15% 并从上方平移一块干净天空填补（糊会留深色云斑）；有贴片的实体静止态必须 1:1 贴回（`e.patch` 走 `SC_ENT_A` 权重会露坑）→ 复测静止态 diff mean 0.4/255（>6 像素 1.7%）。绝对时间驱动 + FNV-1a(scrollId) 定相位 → 多设备同卷同画面；`prefers-reduced-motion` 全冻结回静止构图；零点潮汐期 `env` 0→1 淡入。前端已接：`index.html` 每帧传 `{env:breathEnv, reduce:reduceMotion}`，重建底图时按 `ScrollCtx.id` 定种子；全局呼吸底噪按 P6b 规格**减半**（`BREATH_NEAR/MID/FAR/GLOW` ×0.5）。性能：整幅动态层稳态 1–2.5 ms/帧（headless chromium 手机视口 780×1688 dpr2：正常 34 fps / 减动效 39 fps，容器 CPU 噪声大）；`tests/test_api.py` 全过。待办：P8 意象拖动 + 双指缩放、P9 性能降级与真机验收。

- 审核与限频：审核服务不可用时留言入待审队列（不公开、不丢弃，恢复后自动处理）；限频含设备、IP（加盐哈希、仅限频、不返回）与单卷总留言上限。
- 未做/待定：真实内容审核服务接入（现为本地词表兜底 + 外部接口预留 + 待审队列）、部署域名与 HTTPS、真机视觉回归；拖尾续纸已随布局引擎工作（满 72 条/段自动续段），跨卷唱和/寻宝沿用前端现状。
- 底图规格已定（2026-12-22 用户确认）：4096×1462，每段 72 条（56 锚位 + 16 江面题字），满段拖尾续纸。

## 文档

- `docs/AI-PLANNER-BRIEF.md` — 给下一阶段 AI 规划师的任务书：意象定制需求、禁区/落点、现状缺口与待决策项
- `docs/AI-PLANNER-HANDOVER.md` — 换规划师交接书（2026-12-22，基准提交 `d0c7c3d`）：已落地/未落地清单、实测数据、红线、给新规划师的输出要求
- `docs/PLAN-sprite-customization.md` — 规划师定案：意象定制（sprite）的分阶段计划、判定函数规格、手势状态机、测试与验收
- `docs/PLAN-P6-procedural-scene.md` — P6 后续计划：代码重绘底图 + 真实动态 + 意象拖动（P6–P9 验收与红线）
- `docs/PLAN-breathing-code-background-v2.md` — 规划师定案 v2：把底图拆成意象层、代码重绘 + 真实动态 + 意象自由拖动（P5–P9 分阶段、验收与红线）
- `docs/REPORT-p5-replica.md` — P5 复刻保真实测报告：量化/vtracer 扫描数据、为什么 SSIM 上不去、给用户的三条路（A 保真放宽体积 / B 按预算 0.67 档 / C 程序化重绘）
- `docs/assets/bg-zone-overlay.png` — 底图禁区/固定物/落点叠加核对图（2048×901）
- `docs/assets/p5-replica-compare.jpg` — P5 六行对比图（原图 / faithful / balanced / compact / minimal / 64 色量化位图上限）
- `docs/assets/p6-scene-compare.jpg` — P6 首版对比图；`docs/assets/p6a2-portrait-compare.jpg`（竖屏 原图 | 代码）、`p6a2-portrait.jpg`、`p6a2-landscape.jpg` — P6a 第二轮截图（2026-12-23，commit `4d3a591`）；`p6a3-portrait-compare.jpg` / `p6a3-portrait.jpg` / `p6a3-landscape.jpg` — 美术第三轮截图（`e4668a4`）
- `docs/DESIGN-per-owner-scroll.md` — 每人一卷第一阶段设计：数据模型、路由、MVP 分级
- `docs/HANDOFF_PROMPT.md` — v5 交接文档（生图 API key 已脱敏，勿把任何密钥写进仓库或前端）
- `docs/README-v5.md` — v5 原 README

## 红线

- 不拆单文件、不引框架/CDN/外链字体图片；新增视觉元素 canvas 程序化绘制。
- **红线例外（2026-12-22 经用户批准，见 `docs/PLAN-sprite-customization.md` D1）**：`site/sprites/*.png` 允许作为意象素材的外部图片文件，与 `site/bg.webp` 同一先例；范围仅限意象 sprite、单件 ≤60 KB、缺失时回落占位框。其余视觉元素仍走程序化绘制。
- 标题「千里江山 · 新年题跋」、「待春回」隐印、白鹿画面不动。年份对齐：元旦文案写「二〇二七元旦」，春节副标「二〇二七春节 · 云开鹿现」；用户可见文案不写干支年号与生肖，春节切换由服务端常量判定。
- 红日、雁阵、白鹿禁区不落任何元素。
- `Api` 方法名与返回形状不变；localStorage 键名、`window.__ql`、底部 7 个按钮 id 不变。
- 后端必须含内容审核、限频、防刷；密钥永不进前端与仓库。

## 协作同步约定（Muse 与其他 AI）

1. 开工前先 pull 本仓库，以仓库最新提交为准，不以各自对话记忆为准。
2. 每完成一个阶段就提交，提交信息写清做了什么、验证了什么、还欠什么。
3. 本 README 的「当前状态」随进度更新；设计变更先改 `docs/` 再改代码。
