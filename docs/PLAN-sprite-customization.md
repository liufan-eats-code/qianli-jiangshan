# PLAN · 卷主意象定制（规划师输出）

> 依据：`docs/AI-PLANNER-BRIEF.md`（2026-12-22）。仓库以 `main` 最新提交为准，写作时为 `40412a3`。
> 行号全部取自任务书，**实现前必须复核**。本文件不含代码。
> 底图：`site/bg.webp`，4096×1462，已确认与用户上传图同一张。

---

## 0. 摘要

- 数据模型：**不新增表、不新增路由**。在 `letters` 表上做向后兼容的可选字段扩展（D2 方案 A）。
- 坐标：线上协议不变（段内像素），新增规则以"整图百分比"统一定义，前后端各一份、用测试锁死一致。
- 禁区数值以**服务端 `FORBID` 为唯一来源**，目测值仅用于核对图，不参与执行。
- 元旦前 MVP：P0、P1、P2（拖动 + 归位，不含双指缩放）、P3（仅保存 pos）。缩放、自留意象的创建、40 件降级放到元旦之后。
- 需要用户拍板：D1（sprites 红线例外）、D2（确认方案 A）、D3（题款禁区），以及 MVP 范围。

---

## 1. 决策

### 1.1 待用户拍板（规划师只给推荐）

| 编号 | 问题 | 选项 | 推荐 | 影响 |
|---|---|---|---|---|
| D1 | 素材放哪里 | A `site/sprites/` 外部文件，需在 README 登记红线例外；B 内嵌 data URI | **A**。底图已是外部文件，sprites 沿用同一先例；内嵌会把单文件推到约 1.5MB 以上 | 红线 |
| D2 | 持久化边界 | A 沿用 `/letters` 一族，可选字段扩展；B 新增路由；C 仅 localStorage | **A**。B 违反"不新增接口"，C 换设备丢卷 | 接口、测试 |
| D3 | 题款禁区 | 只禁右下（代码现状）；只禁左上（目测候选）；两块都禁 | **两块都禁**。左上是目测候选，未经核实；右下是代码事实。左上禁区只损失极小的摆放面积 | 落点规则 |
| MVP | 元旦前范围 | 全量；或 P0–P2 拖动归位 + P3 仅 pos | **后者** | 工期 |

### 1.2 规划师已定（D4–D9）

**D4 坐标系**
- 线上字段仍是段内像素 `pos_x / pos_y`，协议不变。
- 百分比定义仅对第 0 段生效：`u = x / W`，`v = y / H`，`W = 4096`，`H = 1462`。
- 禁区与固定物**只对第 0 段**生效；续纸段（seg ≥ 1）没有原图，无禁区，但沿用同一套陆/水 y 带规则。
- 锚点统一为元素**底部中心**（基座）。sprite 向上生长，AABB 为 `[x - w/2, x + w/2] × [y - h, y]`。
- 统一函数签名：`landingOk(type, seg, x, y, scale) → { ok, reason }`，`reason ∈ { forbidden, fixed, sky, region, overlap, bounds }`。

**D5 "同屏 > 40 件" 降级**
- 计数口径：当前视口内（经相机变换后）与视口 AABB 相交的意象数，包括留言生成的与自留意象。
- 超过 40 时：关闭呼吸与阴影；z 序靠后的超额部分每 2 帧绘制一次；视口外不绘制。
- 实测方法见 §7。

**D6 间距与遮挡**
- 判定用渲染尺寸：`base_w × scale × depth(v)`。
- 两个 AABB 不得相交，且边缘间距 ≥ 候选元素渲染宽度的一半。
- **旋转用 AABB**（rotation 本轮恒为 0，字段只预留）。

**D7 手势**：见 §6。

**D8 旧数据兼容**
- `kind = anchor | text` 保持现有 `drawBoat / drawTree / drawPav / drawStele` 绘制，不改。
- 只有 `kind = sprite` 走新分支。
- 旧行 `sprite_id = NULL, scale = 1, rotation = 0`，渲染与现状完全一致。

**D9 权限**
- 卷主对本卷全部 `letters`（包括别人留言生成的）可 pos、hide、delete：校验 `scroll.owner == 当前设备`，**不校验 `letter.author`**。
- 访客调用卷主接口一律返回 **404**，不区分"不存在"与"非卷主"。实现前需复核现有 `owner_pos / owner_hide / owner_delete` 是否统一。

---

## 2. 分阶段计划

| 阶段 | 工期 | 内容 | 可独立上线 | 回滚 |
|---|---|---|---|---|
| **P0** | 1 天 | 迁移增列；sprite 加载器 + 占位框；只读渲染 sprite 行 | 是，访客无感 | 功能开关 `SPRITES=0` |
| **P1** | 2 天 | 禁区 / 固定物 / 陆水区域统一（前后端 + 奇偶测试）；更新 `test_api.py` 的落点断言 | 是 | 同上 |
| **P2** | 3 天 | 卷主手势：长按拎起、拖动、松手校验、归位、隐藏/删除入口；访客不变 | 是 | 关闭手势入口 |
| **P3** | 1 天 | 持久化：`/pos` 接收 scale 与 reset；卷主创建 sprite 行 | 是 | 新字段被旧客户端忽略 |
| **P4** | 1 天 | 40 件降级；真机验收 | 是 | `lowPerf` 强制关 |

- 全量合计约 8 天，离元旦约 10 天，几乎没有余量。
- **元旦前 MVP = P0 + P1 + P2（去掉双指缩放）+ P3（只存 pos）。**
- 双指缩放、sprite 创建、40 件降级放到元旦之后。
- 美术资产（约 20 件、风格统一）也是关键路径，需要和 P0 并行准备。

---

## 3. 逐文件改动清单

### `server/server.py`（行号取自任务书，需复核）

| 位置 | 改动 |
|---|---|
| 启动迁移（约 95–125 行表结构处） | `PRAGMA table_info(letters)`，缺列则 `ALTER TABLE ADD COLUMN`：`sprite_id TEXT NULL`、`scale REAL DEFAULT 1.0`、`rotation REAL DEFAULT 0`。幂等 |
| 常量（约 53–83 行） | 新增 `BASE_W`、`SPRITE_META`、`LAND_L/LAND_R/WATER_BOAT`、`FIXED`、`FORBID` 增补题款左上（取决于 D3） |
| `in_forbidden`（约 195–200 行） | 增加 `seg` 参数，仅 seg=0 检查 F1–F5 |
| `landing_ok`（约 69–83 行） | 替换为 §5 的统一实现，返回 `reason` |
| `api_write`（约 507 行起） | 创建接受 `kind='sprite'`、`sprite_id`、`scale`；sprite 仅卷主可创建，访客 404 |
| `owner_pos`（约 507–742 行区间） | 接受可选 `scale`（clamp 0.6–1.6）与 `reset`（true 则算默认位）；旧请求体不变 |
| 默认位（新函数） | `default_pos(letter)`：按 id 哈希从该类型的固定候选列表取位，被占则顺延。确定性，不依赖加载顺序 |
| 响应 | 返回的 letter 对象多出三个字段，旧客户端忽略即可 |

### `site/index.html`（行号取自任务书，需复核）

| 位置 | 改动 |
|---|---|
| 常量区（约 149–203 行） | 增加与服务端完全相同的 `BASE_W / SPRITE_META / LAND / WATER / FIXED / FORBID`；`FORBID` 与服务端保持一致 |
| `inForbidden`（约 501 行）| 增加 `seg` 参数，与服务端同逻辑 |
| 新增 `landingOk`、`depthOf(v)`、`footprint()` | 与服务端一一对应 |
| `drawElement`（约 1227–1265 行） | 分支：`sprite_id` 为空走原绘制；否则从 sprite 缓存 `drawImage`，应用 scale 与 depth |
| 新增 sprite 加载器 | 按需加载，缺图画占位框；离屏缓存，每件预渲染 scale=1 位图 |
| 指针事件（约 1413–1501 行） | 按 §6 状态机改写，仅对 owner 角色生效 |
| `handleTap`（约 1527–1554 行） | 点到自留意象时弹工具条，不弹题跋卡 |
| `renderScrollTools`（约 1715–1757 行） | 增加「归位」按钮，仅在选中且 `pos_custom=1` 时可用 |
| `Api.moveLetter` | 增加可选第 4 参数 `{scale, reset}`，**方法名与返回形状不变** |
| `render` / `lowPerf`（约 2391–2450 行） | 增加视口内意象计数，超 40 触发 §7 降级 |
| `window.__ql` | 暴露 `visibleCount` 便于测试 |

### `site/sprites/`（新增，需 D1 批准）
- 文件命名沿用任务书：`boat-01.png`、`tree-01.png`、`pavilion-01.png`、`stele-01.png`、`rock-01.png`、`plum-01.png`，每类至少 3 款。
- 透明 PNG 或 WebP，底部中心为基座。

### `README.md`
- 红线例外登记：`site/sprites/` 外部素材，原因与范围。
- 更新「当前状态」。

### `docs/`
- 新增 `docs/PLAN-sprite-customization.md`（即本文件的仓库版本）。
- 更新 `docs/DESIGN-per-owner-scroll.md`：`elements` 表**不落地**，改为 letters 字段扩展，并注明原因。

### `tests/test_api.py`
- 约 85–90 行的 `(2000, 1050)`：改为明确的合法点与非法点，不再依赖模糊区域。
- 约 133–142 行的 boat/tree 断言：按 §5 复核。
- 新增用例，见 §8。

---

## 4. 数据与 API 映射

### 字段

| 字段 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `kind` | TEXT | `anchor` | 取值 `anchor / text / sprite`；sprite 为新增 |
| `sprite_id` | TEXT NULL | NULL | 如 `tree-01`；NULL 表示程序化绘制 |
| `scale` | REAL | 1.0 | 允许 0.6–1.6 |
| `rotation` | REAL | 0 | 本轮恒为 0，仅预留 |
| `pos_x, pos_y` | REAL | 默认位 | 段内像素，基座中心 |
| `pos_custom` | INT | 0 | 1 表示卷主摆放过 |
| `hidden` | INT | 0 | **复用**：隐藏意象；对 text 类留言同时隐藏题跋（沿用现有语义） |
| `text` | TEXT NULL | NULL | sprite 行可为空 |

### 端点（均为现有路由）

| 方法 路径 | 请求体（新增字段均可选） | 响应 | 权限 |
|---|---|---|---|
| `POST /api/scrolls/:id/letters` | 新增 `kind='sprite'`、`sprite_id`、`scale` | letter 对象 | sprite 仅卷主，访客 404 |
| `POST /api/scrolls/:id/letters/:lid/pos` | `{x, y}`；可选 `scale`；可选 `reset: true` | letter 对象 | 卷主，访客 404 |
| `POST .../letters/:lid/hide` | 不变 | 不变 | 卷主 |
| `POST .../letters/:lid/delete` | 不变 | 不变 | 卷主 |

### 兼容性（必须有测试）
- 旧请求体（只有 x、y）行为不变。
- 旧响应被旧客户端读取时不报错（多出字段）。
- 旧数据库文件启动后自动迁移，旧行渲染与迁移前一致。

---

## 5. 判定函数规格（前后端一致）

### 常量（W=4096，H=1462，单位：整图百分比，[x0,x1]×[y0,y1]）

```
FORBID（服务端为准）
  F1 红日        [0.588, 0.655] × [0.205, 0.355]
  F2 雁阵        [0.402, 0.542] × [0.252, 0.352]
  F3 白鹿        [0.742, 0.792] × [0.268, 0.334]
  F4 题款右下    [0.961, 0.995] × [0.773, 0.941]   （仅 seg=0）
  F5 题款左上    [0.000, 0.080] × [0.000, 0.180]   （仅 seg=0，取决于 D3）

FIXED（原图固定物，不可拖，新元素不得相交；仅 seg=0）
  X1 左侧亭台瀑布 [0.20, 0.27] × [0.38, 0.68]
  X2 右侧亭桥     [0.60, 0.74] × [0.58, 0.73]
  X3 左侧梅丛     [0.07, 0.30] × [0.54, 0.78]
  X4 右侧梅花     [0.67, 0.73] × [0.72, 0.85]
  X5 右侧瀑布     [0.82, 0.87] × [0.77, 0.92]
  X6 江面渔舟     [0.43, 0.49] × [0.74, 0.80]

LAND_L  [0.00, 0.45] × [0.66, 0.95]
LAND_R  [0.44, 0.95] × [0.70, 0.95]
WATER   [0.28, 0.60] × [0.60, 0.84]
SKY_Y   0.25
```

> 注：FIXED 与 LAND/WATER 的数值来自任务书，属目测，需用叠加核对图确认。**FORBID 以服务端为准**。

### 基础尺寸（像素，缩放前，占位用，资产到位后按真实尺寸替换）

```
BASE_W = { boat: 180, tree: 150, pav: 220, stele: 80, rock: 160, plum: 200 }
```

### 深度缩放（远处变小，只影响渲染与判定，不存储）

```
depth(v) = 0.75 + 0.25 * clamp((v - 0.55) / 0.40, 0, 1)
渲染尺寸 = BASE_W × scale × depth(v)
```

### 判定

```
landingOk(type, seg, x, y, scale):
  v = y / H;  h = BASE_W[type] × scale × depth(v)  (按宽高比 1:1 占位)
  AABB = [x - w/2, x + w/2] × [y - h, y]   （归一化到 0–1 后比较）

  1. bounds：AABB 不得超出 [0,1]×[0,1]                           → 'bounds'
  2. sky：  AABB 顶部 < SKY_Y                                    → 'sky'
  3. seg=0 且 AABB 与任一 FORBID 相交                            → 'forbidden'
  4. seg=0 且 AABB 与任一 FIXED 相交                             → 'fixed'
  5. 按类型：
     boat:          AABB 完全在 WATER 内，且与 LAND_L、LAND_R 不相交   → 'region'
     tree/pav/stele: AABB 完全在 LAND_L 或 LAND_R 内                  → 'region'
  6. 与同段其他意象（未隐藏）的 AABB 间距 ≥ 候选渲染宽度 / 2          → 'overlap'
  全部通过 → ok
```

**关于水域与陆地的冲突：** 任务书的 WATER（x 28–60%，y 60–84%）与 LAND_L（x 0–45%，y 66–95%）、LAND_R（x 44–95%，y 70–95%）相交。规则 5 要求 boat 的 AABB 完全落在 WATER 内且不与陆地相交，因此实际可放小舟的区域远小于任务书的字面范围，大致是中央江面的一条带。**这一点需要用叠加核对图确认是否合理。** 若觉得可用面积太小，应在核对后调整 WATER 的范围，而不是放宽判定。

---

## 6. 手势状态机（D7）

### 状态
`IDLE` · `PRESSING` · `LIFTED` · `PINCH_ELEM` · `CAMERA`

### 事件表

| 当前状态 | 事件 | 条件 | 下一状态 | 动作 |
|---|---|---|---|---|
| IDLE | pointerdown 于 owner 可见的意象 | 角色 = owner | PRESSING | 记录起点，启动 350ms 计时 |
| IDLE | pointerdown 于他人卷或访客 | — | IDLE | 仅响应点按（弹题跋卡） |
| IDLE | pointerdown 于空白 | — | CAMERA | 相机平移 |
| PRESSING | pointermove | 位移 > 8px | CAMERA | 取消元素，转为平移 |
| PRESSING | 计时到 | 位移 ≤ 8px | LIFTED | 震动 10ms（若支持）；元素置顶、加投影 |
| PRESSING | pointerup | 未到 350ms | IDLE | 视为点按 |
| PRESSING | 第二指按下 | — | CAMERA | 取消元素，进入相机双指缩放 |
| LIFTED | pointermove | — | LIFTED | 更新临时位置；按 `landingOk` 每帧显示绿/红框 |
| LIFTED | 第二指按下 | — | PINCH_ELEM | 记录初始距离 |
| LIFTED | pointerup | `landingOk` 通过 | IDLE | `Api.moveLetter(id, x, y, {scale})` |
| LIFTED | pointerup | 不通过 | IDLE | 回到起点，toast「这里不能落位」 |
| PINCH_ELEM | 两指距离变化 | — | PINCH_ELEM | scale = clamp(初始 × 比例, 0.6, 1.6)；实时重算判定 |
| PINCH_ELEM | 一指抬起 | — | LIFTED | 保持拎起，继续拖动 |
| PINCH_ELEM | 全部抬起 | 通过 | IDLE | 提交 |
| PINCH_ELEM | 全部抬起 | 不通过 | IDLE | 回滚 |
| 任意 | pointercancel / visibilitychange / 路由变化 | — | IDLE | 回滚到起点 |
| CAMERA | 双指 | — | CAMERA | 相机缩放（现有行为） |

### 约束
- LIFTED 期间设置 `touch-action: none`，避免被浏览器接管。
- 画布容器设置 `-webkit-touch-callout: none; user-select: none`，防止 iOS 长按弹出菜单。
- 访客角色永远不进入 PRESSING、LIFTED、PINCH_ELEM。
- 归位：选中自己的已摆放意象后点「归位」，调用 `/pos` 且 `reset=true`，服务端计算默认位。

---

## 7. 性能预算与降级

### 资产预算
- 每件 sprite PNG ≤ 60 KB，最长边 ≤ 1024 px；WebP 优先。
- sprite 合计 ≤ 1 MB（外部文件，不计入单文件体积，但计入首屏流量）。
- 首屏只加载当前卷中实际用到的 sprite；其余按需加载。

### 渲染
- 每件 sprite 预渲染一张 scale=1 的离屏位图，运行时只做 `drawImage` 与 transform。
- 静止底图只绘制一次；动态意象单独一层，每帧只清除动态层。
- 视口外意象不绘制（AABB 剔除）。

### 40 件阈值实测
1. Chrome DevTools：CPU 4× 限速，合成 60 件意象，记录 `frameEma`。
2. 实机：iPhone（近两年机型）与一台安卓中端机，同样 60 件。
3. 目标：40 件 ≥ 45 fps；60 件 ≥ 30 fps。
4. 不达标时优先关阴影，再关呼吸，再隔帧绘制远处意象。

---

## 8. 测试与验收

### 机器可验证（`python3 tests/test_api.py`）
- 落点：红日、雁阵、白鹿、题款右下处落点被拒（`forbidden`）。
- 落点：题款左上（若 D3 通过）被拒。
- 落点：小舟落陆地被拒（`region`）；树落水面被拒（`region`）。
- 落点：固定物上被拒（`fixed`）。
- 落点：天空（y < 25%）被拒（`sky`）。
- 间距：两棵树过近被拒（`overlap`）。
- 权限：访客调用卷主 pos / hide / delete 均返回 404。
- 权限：卷主可移动别人留言生成的意象。
- 归位：`reset=true` 后位置等于服务端默认位，且确定性（两次调用一致）。
- 缩放：scale 超界被 clamp。
- 兼容：旧请求体（只有 x、y）行为不变。
- 迁移：旧数据库文件启动后自动增列，旧行渲染字段正确。
- 一致性：解析 `site/index.html` 的常量块，与 `server.py` 的常量逐项相等（奇偶测试）。

### 手测（390×844 视口）
- iOS Safari、安卓 Chrome、微信内置浏览器各一遍。
- 长按拎起、拖动、松手校验、回滚、归位、隐藏、删除。
- 访客视角：无拎起、无工具条、点按仍弹题跋卡。
- 零点潮汐与拖动不冲突。

### 视觉核对
- 用叠加核对图确认 FIXED、LAND、WATER 的范围与画面一致。核对结果写入 `docs/assets/`。

---

## 9. 风险

| 风险 | 影响 | 应对 |
|---|---|---|
| 美术资产赶不上 | P2 无可摆放的素材 | 先用占位框验证交互；资产到位前只摆放留言生成的意象 |
| WATER 与陆地区域相交，可放小舟的面积很小 | 小舟体验差 | 用叠加图核对后调整 WATER，不放宽判定 |
| 任务书的目测坐标与画面有偏差 | 禁区与实际不符 | 以服务端 FORBID 为执行依据，目测值全部经叠加图确认 |
| iOS 长按触发系统行为 | 拖动失效 | CSS 与 `touch-action` 约束，真机验证 |
| 微信内置浏览器 canvas 性能 | 掉帧 | 第 7 节的降级与实测 |
| 旧客户端读到新字段 | 报错 | 字段只增不改，测试覆盖 |
| 元旦前时间不足 | 功能不全 | MVP 范围已收窄，见第 2 节 |
