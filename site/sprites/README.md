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

目录已接入渲染与加载逻辑，素材尚未绘制；把 PNG 按命名放入本目录即自动生效。
