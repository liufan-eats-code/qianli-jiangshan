# 交接书 · 第二轮 AI 规划师

> 日期：2026-12-22（Asia/Shanghai）
> 仓库：`liufan-eats-code/qianli-jiangshan`，分支 `main`，基准提交 `d0c7c3d`
> 读者：接手的 AI 规划师 —— **只出方案与规格，不写代码**
> 开工先 `git pull`。一切以仓库最新提交为准；这份文件是快照，不是规范。

---

## 0. 三十秒版

- 产品：2027 元旦线上 H5「千里江山」。**每人一卷**（`/?s=<scrollId>`）：卷主拥有一幅自己的山水卷，可把意象（小舟 / 树 / 小亭 / 石碑 / 山石 / 梅枝）拖到卷上喜欢的位置；访客可看、可留言（审核后显示）、可赏印、唱和。
- 上一轮（本日）：策划「卷主意象定制」。上任规划师的定案在 `docs/PLAN-sprite-customization.md`（决策 D1–D9、阶段 P0–P4、判定规格、手势状态机、性能预算、验收清单）。
- 已经落地：**P0–P3 完成并提交**（`d1f4780` 实现；`d0c7c3d` 补齐 18 张素材 PNG）。`python3 tests/test_api.py` 全过（约 2.5 秒，连跑 10 轮全绿）。
- **没落地的**：P4（同屏 40 件降级、真机验收）、双指缩放元素、自留意象的前端入口、`SPRITES=0` 功能开关、离屏预渲染/视口裁剪。
- 现在换了你：请接手**收尾 + 下一阶段规划**。见 §5、§6。

---

## 1. 必读文件（按顺序）

| 文件 | 用途 | 注意 |
|---|---|---|
| `README.md` | 现状、架构、红线、文档索引 | 当前状态一节可信 |
| `docs/PLAN-sprite-customization.md` | 上任规划师定案 D1–D9 / P0–P4 / 判定规格 / 手势状态机 / 性能与验收 | **已执行的基线**；但有 5 处与代码不符，见 §3.3 |
| `docs/AI-PLANNER-BRIEF.md` | 上一轮任务书：需求原文、禁区/固定物/落点规则、红线 | 它的 §4「仓库现状」写着「尚未写任何代码」，**已过期**，只当背景 |
| `docs/DESIGN-per-owner-scroll.md` | 每人一卷第一阶段设计（数据模型、路由、MVP 分级） | 已实现 |
| `docs/HANDOFF_PROMPT.md` | v5 交接：红线、路由表、代码地图、提交流程 | 历史文档，字段可能漂移，以代码为准 |
| `site/sprites/README.md` | 18 张素材的规格、生成方式、来源约束 | |
| `server/README.md` | 服务端运行方式与环境变量（`PORT` 默认 8787、`DB_PATH`、`SPRING_SWITCH_ISO`；`server.py` 现有 `HOST`，默认 `0.0.0.0`，部署时可设 `127.0.0.1` 只给 nginx 反代） | |
| `tests/test_api.py` | 机器验收脚本 | 你新提的验收项最好能落到这里 |

代码地图（`d0c7c3d`，行号会漂移，先 grep 确认）：
- `server/server.py`：`ZONE`/`POOL`/`SLOTS`（56–95）→ `clamp_scale`(96) / `depth_of`(104) / `letter_type`(131) / `footprint`(137) / `landing_ok`(143) / `_others_for`(168) / `default_pos`(177) / `_migrate`(232) / `letter_json`(479) / `act_sprite`(702) / `owner_pos`(869) / `owner_hide`(903) / `owner_delete`(913)。
- `site/index.html`：`ZONE` 与 `SCALE_MIN=0.6, SCALE_MAX=1.6, FORBID_TOL=0.6`（~176–190）→ `normalize`(263) → `spriteW / footprintPx / pctRect / rectsHit / rectGap / landingOk / siteOthers`（525–555）→ `Api`（~950）→ sprite 加载与绘制 `spriteCache/getSprite/preloadSprites/drawSpritePlaceholder/drawSprite`（1293–1340）→ `drawElement`（1341）→ 手势区（1520–1670）→ 调试钩子 `window.__ql`（~2610）。

---

## 2. 怎么跑、怎么验

```bash
cd qianli-jiangshan
python3 server/server.py          # 默认 8787（HOST 默认 0.0.0.0）；访问 /、/?s=<scrollId>
python3 tests/test_api.py         # 起临时服务跑全流程，2–3 秒，exit 0 为过
```

环境：Python 3.10.12 标准库 + 内置 sqlite3（**无第三方依赖**）；前端单页原生 JS + Canvas 2D（**无框架、无 CDN、无外链**）；本机另有 node v24、PIL 12.3（素材处理用）。Node 不是运行依赖。

---

## 3. 已经落地的（可直接当现状）

### 3.1 上一轮 D1–D9 的状态

| 编号 | 决策 | 状态 |
|---|---|---|
| D1 | 素材落位 `site/sprites/`，作为 README 红线的例外（仅意象、单件 ≤60 KB） | ✅ README 第 30 行 + `site/sprites/README.md` 登记 |
| D2 | 持久化沿用 `letters` 可选字段 | ✅ `sprite_id` / `scale` / `rotation` + 幂等 `ALTER TABLE` 迁移（`_migrate` 245 行） |
| D3 | 题款禁区两块都禁（`题款` 96.1–99.5 × 77.3–94.1 与 `题款左` 0–8 × 0–18） | ✅ `ZONE.FORBID` 共 5 条（另 3 条是红日/雁阵/白鹿） |
| D4 | 坐标/判定前后端统一 | ✅ 同名常量 `ZONE`（测试逐项奇偶）+ 同构 `landingOk`/`landing_ok`，都返回 `{ok, reason}`；`seg==0` 才有禁区/固定物 |
| D5 | 同屏 >40 件降级 | ❌ **未实现**（无 `visibleCount`，只有原来的 `frameEma` lowPerf 减雾雪） |
| D6 | 间距 = AABB 不交且间隙 ≥ 候选渲染宽 / 2；旋转按 AABB | ✅ 判定已实现；`rotation` 字段预留恒 0 |
| D7 | 手势状态机（长按 350ms 拎起 → 拖动 → 松手校验 → 失败回滚；归位；双指缩放元素） | ⚠️ **部分**：长按/拖动/绿红框/回滚/归位做了；`PINCH_ELEM` 双指缩放元素**未做**（双指仍是相机缩放） |
| D8 | 旧数据兼容 | ✅ 老 `anchor/text` 仍走程序化绘制；sprite 缺图/加载失败回落虚线占位框 |
| D9 | 权限：卷主可改/删/隐藏自己卷里的意象，访客一律 404 | ✅ 有测试 |

### 3.2 已实现的细节（复核用）

- **数据**：`letters` 新列 `sprite_id TEXT`、`scale REAL NOT NULL DEFAULT 1.0`、`rotation REAL NOT NULL DEFAULT 0`；`kind` 现取值 `anchor / text / sprite`；`scale` 夹在 `0.6–1.6`（`clamp_scale` / `clampScale`）。
- **常量**（前后端完全一致，测试奇偶校验）：`W=4096, H=1462, SKY_Y=25`；`FORBID` 5 条；`FIXED` 6 条；`LAND=[[0,45,66,95],[44,95,70,95]]`；`WATER=[[28,60,60,84]]`；`BASE_W={boat:180, tree:150, pav:220, stele:80, rock:160, plum:200}`；`SPRITE_META` 18 项（6 类 × 3 款：`boat-01..03 / tree-01..03 / pavilion-01..03 / stele-01..03 / rock-01..03 / plum-01..03`）。
- **判定**：`landingOk(type, seg, x, y, scale, others)` 顺序 = 已知类型 → 卷面边界 → 天空线 → （seg 0）禁区(±0.6%) → 固定物 → 陆/水区域（AABB 必须完整落在某个 zone；boat 只认 WATER，其余只认 LAND）→ 与同段其他意象的 AABB 间隙 ≥ 自身半宽。拒绝原因 `bounds/sky/forbidden/fixed/region/overlap`，服务端映射 `ZONE_ERR` 中文文案，前端有对应 `REASON_TEXT`。
- **尺寸与深度**：渲染宽 `w = BASE_W[type] × scale × depth(y/H)`，`depth(v)=0.75+0.25·clamp((v−0.55)/0.40)`；锚点 = 底部中心（`drawImage(img, −w/2, −w, w, w)`）；判定框同宽、高=宽的方形。
- **手势**（`site/index.html` 1520–1670）：卷主在已摆放意象上按住 350 ms（期间位移 <8px）→ 拎起（震动 12ms、toast「拎起来了」）→ 拖动（每帧 `landingOk` 画绿/红虚框）→ 松手通过则 `POST /pos`，不通过回滚 + toast 原因；`pointercancel` 回滚；按住后移动 ≥8px 则取消拎起转相机平移；双指落下取消拎起转相机捏合；点击（<420 ms 未拖）走 `handleTap` 弹层，弹层里有「归位」`#pReset`（`/pos` `{reset:true}`）。
- **接口**：
  - `POST /api/scrolls/:id/letters` `{kind:'sprite', spriteId, scale?, x?, y?}` → 201，仅卷主（访客 404）；未知 spriteId → 400；给了 x/y 就按 `landing_ok` 校验（不合法 400），不给则落 `default_pos()`；不走审核、不占每日留言额度，但**计入** `SCROLL_LETTER_CAP`（1440）。
  - `POST /api/scrolls/:id/letters/:lid/pos` `{seg,x,y,scale?,reset?}` → 200；越界 400「位置超出卷面」，判定不过 400 + 原因文案；`reset:true` 回到默认位且确定（两次一致）。
  - `letter_json` 多返回 `spriteId / scale / rotation`；`pos` 结构不变。
- **渲染**：`getSprite(id)` 懒加载 `sprites/<id>.png`，onload/onerror 置 `ready/failed`；`drawElement` 对 `s.spriteId` 走 `drawSprite`，否则旧程序化 `drawBoat/drawTree/drawPav/drawStele`；`drawLetterSeals` 印章照旧。**无离屏预渲染、无视口裁剪、无旋转**。
- **素材**：18 张，全部 512×512、透明背景（P 模式 256 色 + palette transparency）、底部贴齐、2% 透明边、单件 26–58 KB、合计 856 KB；由用户提供的生图接口 `gpt-image-2.6-sunburst`（quality=high, background=transparent）生成，提示词排除了文字/水印/边框/投影；`stele-03` 首版带伪刻字已重生成。处理脚本在 `/tmp/process_sprites.py`（未入库，需处理新图时重写亦可）。
- **测试（`tests/test_api.py`）新增**：sprite 创建权限/校验/不占留言池；boat 落水（1% 网格扫描）；树落深水 / 落禁区被拒；默认位与归位确定性；访客 404；旧请求体兼容；**素材预算断言**（18 件齐、PNG、方形、≤1024px、≤60 KB）；旧库缺列自动迁移（`sprite_id/scale/rotation`）；前后端常量奇偶。两处去抖：落点扫描改 1% 细网格、服务启动等待 5s→15s。

### 3.3 与 PLAN 文档的偏差（避免你按文档误判）

1. PLAN §7 写的 `SPRITES=0` 功能开关**没有实现**（唯一兜底是缺图回落占位框）。
2. PLAN §6 的 `PINCH_ELEM`（双指缩放元素）**没有实现**；`/pos` 已接收 `scale`，但前端没有任何路径发它（手势与 `Api.moveLetter` 都没带 scale），也就是说**目前用户改不了意象大小**。
3. PLAN §7 的「离屏预渲染 scale=1」「视口外不绘」**没有实现**：`preloadSprites` 只为 `lettersList` 里出现的 sprite 建 Image，绘制时无剔除。
4. P3 里「卷主创建 sprite 行」只到接口层：**前端没有任何「添加意象」入口**（弹层、工具条里都没有），卷主想加只能自己发请求。
5. P4「40 件降级」和「真机验收」未做（见 §5）。

---

## 4. 现状数据（可直接引用的实测）

| 类型 | 1% 网格可行落点（无邻居、scale=1） | 可行 y% | 可行 x% |
|---|---|---|---|
| boat | 263 | 71–84 | 32–58 |
| tree | 936 | 75–95 | 2–93 |
| pav | 440 | 80–95 | 3–92 |
| stele | 1509 | 71–95 | 1–94 |
| rock | 881 | 76–95 | 2–93 |
| plum | 532 | 79–95 | 3–92 |

（`landing_ok(type, 0, x%, y%, 1.0, ())` 全网格枚举；boat 被 `FIXED` 里「江面渔舟」与 `WATER` 边界切成两段窄带，可用面积极小。这只是现状数据，是否调整是你的决策。）

其他：`tests/test_api.py` 全绿 ≈ 2.5 s；`site/index.html` 125 KB；`site/bg.webp` 4096×1462；sprite 合计 856 KB；本机无浏览器可跑真机/截图自动化（只有 node 与 PIL），**视觉与手感只能靠人工手测**。

---

## 5. 已知缺口（按实现方观察，不是规划结论）

| 编号 | 缺口 | 证据 / 影响 |
|---|---|---|
| O1 | P4 未做：同屏 40 件降级 | 无 `visibleCount`；`window.__ql` 没暴露；现有只有 `frameEma` 低端减雾雪。当前每卷 `approved` 字母上限 1440（含 sprite），实际卷大多只有十几条 |
| O2 | 双指缩放元素未做；用户无法改大小 | `scale` 字段、`/pos`、`clamp_scale` 都在，前端缺手势与发送 |
| O3 | 自留意象无前端入口 | 只有 `POST /letters kind=sprite`；卷主无法自己「加一棵树」 |
| O4 | 无 `SPRITES=0` 回滚开关 | 缺图只回落占位框 |
| O5 | 素材为 AI 生成，未经人工确认 | 风格/清晰度/六类是否够，需人眼过一遍；换图只需同名覆盖（≤60 KB 断言会卡住超大件） |
| O6 | 占位是 1:1 方形，`BASE_W` 是目测值 | 素材实际宽高比不一（如 boat 扁长、tree 竖高），现在按 `w×w` 拉伸绘制；改真实宽高比要动 `footprint*` 前后端 + 测试 |
| O7 | 小舟可落面积过小（263/10000 格） | 见 §4；留言自带的舟锚点（`POOL.boat` 12 个）与卷主自留的舟都会继续挤占 WATER，多船时更紧 |
| O8 | 真机未验收 | iOS Safari / 安卓 Chrome / 微信内置：350 ms 长按手感、`touch-action`、双指与拖动冲突、置顶、拖动时判色、性能、零点潮汐特效与拖动的叠加 |
| O9 | 前端手势无自动化 | 测试只验接口与常量；手势/渲染没有 headless 覆盖 |
| O10 | 隐藏/删除对 sprite 是否走通未专门验证 | 走通用 `owner_hide/owner_delete`，接口测试覆盖的是留言类；弹层里工具条对 sprite 的展示无人手测 |
| O11 | 旧 backlog（与意象无关） | 真实审核服务（现为词表 + 启发式）、HTTPS/域名部署、多端视觉回归 |

---

## 6. 请你输出什么

1. **对 O1–O11 逐项：做 / 不做 / 什么时候做**，并给下一阶段的 P 编号与工期（沿用 P5、P6… 方便对照）。
2. 每个需要拍板的决策：**≥2 个方案 + 推荐 + 代价**。至少覆盖：
   - 双指缩放元素要不要做、做到什么程度（只缩放 vs 缩放+旋转；是否允许拖动中缩放）
   - 「40 件降级」的计数口径与降级手段（按 PLAN §7 的规格复核；是否改为按卷总意象数而非视口数）
   - 自留意象的前端入口形态（素材选择器？入口位置？限额？与「每人一卷」的视觉风格怎么一致）
   - 是否把 `BASE_W`/占位从 1:1 改成真实宽高比（附最少改动面）
   - 小舟落点太紧要不要改 `WATER` / `FIXED`（这是底图事实，改动=改底图语义，风险自评）
   - 素材是否需要人工复核、要不要补款式、是否引入 WebP
   - 是否补 `SPRITES=0` 开关
3. 逐文件改动点（函数级 + 行号参考；**注明需复核**）。
4. 验收清单：能机器验的落到 `tests/test_api.py`（写明断言），不能的给「手测脚本」（390×844，逐条可勾选）。
5. **不要写代码、不要改仓库**；输出 Markdown 文档即可（建议直接给 `docs/PLAN-*.md` 的草稿，我（实现方）来落）。

用户偏好（历史得知）：要表格、要数字与实测、反对空话；已确认的事实不要重复问；D 类决策可全权拍板但要把「为什么」和「代价」写清；红线见 §7。

---

## 7. 红线（不得违反）

- 底图 `site/bg.webp`（4096×1462）**不替换、不压缩、不裁剪、不重画**。
- 视觉素材除 `site/bg.webp` 与 `site/sprites/*.png` 外一律**程序化 Canvas 绘制**；不引入外部字体、图片、脚本、CDN、外链。
- `site/sprites/` 是唯一经用户批准的图片例外：仅意象 sprite、**单件 ≤60 KB**、缺失必须回落占位框。
- **任何密钥不得写入仓库、前端、文档**（生图 API key 只在用户会话里给过，需要时向用户要）。
- 留言（`kind=anchor/text`）仍须先审核再显示，不绕过审核接口；访客对他人卷的管理接口一律 404。
- 不引入第三方依赖：服务端标准库 + sqlite3，前端原生 JS。
- 数据模型改动必须**向后兼容**（旧库自动迁移、旧请求体仍可解析，并有测试）。
- 用户拍板前的功能默认关或可回滚（这条上任没做到，见 O4）。
- 文档与代码同步：改了行为就改 `README.md`「当前状态」；新文档入 `docs/` 并在 README 文档索引里加一行。

---

## 8. 交接一句话

上一轮把「能拖、能存、能判、有素材」的 MVP 做完了；留下的是**手感与入口**（缩放元素、自留入口）、**规模与性能**（40 件降级、预渲染/裁剪）、**真实感**（真机验收、素材复核、宽高比）和**可回滚性**（功能开关）。请从「用户在手机上一打开，第一分钟能不能玩得顺」倒推优先级。

---

*本文件由实现方（lead）写于 2026-12-22，随 `d0c7c3d` 之后提交。若你看到时仓库已有新提交，先 `git log` 和 `git diff d0c7c3d..HEAD --stat` 看新增了什么再看本文件。*
