# site/sprites · 意象素材

红线例外：本目录允许放外部图片文件（经用户批准，见 `docs/PLAN-sprite-customization.md` D1），
与 `site/bg.webp` 同一先例；范围仅限意象 sprite，其余视觉元素仍由 canvas 程序化绘制。

## 约定

- 命名：`<类型>-<两位序号>.png`，文件名即 `spriteId`，需在 `server/server.py` 与 `site/index.html`
  的 `SPRITE_META` 里同时登记（当前已登记 18 个：boat/tree/pavilion/stele/rock/plum 各 01–03）。
- 格式：透明背景 PNG（服务端已支持 `image/png`），单件 ≤ 60 KB，最长边 ≤ 1024 px。
- 基座：**底部中心**为锚点，图像向上生长；判定 AABB 暂按 1:1 占位（`BASE_W × scale × depth(y)`），
  素材到位后如需按真实宽高比调整，请同时改前后端 `footprint` / `footprintPx`。
- 缺失回落：文件不存在或加载失败时，前端画虚线占位框并写类型名，不会报错；旧程序化绘制不受影响。

## 当前状态

18 件素材已全部就位（`boat-01..03`、`tree-01..03`、`pavilion-01..03`、`stele-01..03`、`rock-01..03`、
`plum-01..03`），渲染与加载逻辑此前已接入，无需再改代码。

素材规格（`tests/test_api.py` 的「素材预算」断言会校验件数、方形与体积）：

- 512 × 512 px，方形画布，主体底部贴齐、水平居中（2% 透明边），透明背景 PNG。
- 单件 26–58 KB，合计约 856 KB（≤ 1 MB 预算）；P 模式 256 色 + 调色板透明度，浏览器可直接显示。
- 生成方式：由用户提供的生图接口（gpt-image-2.6-sunburst，quality=high，background=transparent）
  按「宋代青绿山水手卷」风格逐件生成，再离线裁掉透明留白、补成方形、量化压缩；提示词里已排除
  文字、水印、边框与投影，`stele-03` 因首批出现伪刻字已重生成。
- 画风与底图 `bg.webp` 一致，均为同源 AI 绘画风格；如需换图，覆盖同名 PNG 即可。
