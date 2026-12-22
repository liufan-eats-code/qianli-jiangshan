# 服务端

零依赖：Python 3.10+ 标准库 + SQLite，同时托管 `../site/` 前端。

```bash
python3 server/server.py          # http://0.0.0.0:8787
python3 tests/test_api.py         # 接口回归
```

打开 `http://<host>:8787/` 即进入（或创建）自己的卷，链接自动变成 `/?s=scrollId`；
把链接发给朋友，对方以访客身份留言。

## 身份（C 方案：匿名设备标识）

前端首次打开生成 128 位随机 deviceId 存 localStorage，请求头 `X-Device-Id`；
服务端只存 SHA-256。无注册、无门槛；换设备或清缓存后凭**恢复码**找回：建卷时生成 20 位去易混字符恢复码，
只展示一次，服务端只存加盐哈希；找回后卷主绑定新设备、旧设备降为访客、
恢复码轮换（旧码失效）。找回接口按 IP 与设备限频每小时 5 次。
卷主可在「我的卷」里生成/重置恢复码。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8787 | 监听端口 |
| `QIANLI_DB` | `server/qianli.db` | SQLite 路径，部署时放持久卷并定期备份 |
| `QIANLI_SITE` | `../site` | 前端目录 |
| `DAILY_LIMIT` | 3 | 每访客每卷每日留言上限（唱和计入，卷主不限） |
| `IP_SCROLL_DAILY_LIMIT` | 10 | 同 IP 每卷每日留言上限 |
| `IP_DAILY_LIMIT` | 30 | 同 IP 每日留言总上限 |
| `SCROLL_LETTER_CAP` | 1440 | 单卷总留言上限 |
| `TRUST_PROXY` | 无 | 设为 1 时信任 `X-Forwarded-For` 取真实 IP（仅反向代理后） |
| `MODERATION_URL` | 无 | 外部内容审核接口：`POST {text}` → `{ok: bool}` |
| `MODERATION_KEY` | 无 | 审核接口 Bearer key（只放服务端环境，勿进仓库） |
| `BLOCK_WORDS_FILE` | `server/block_words.txt` | 本地敏感词表，一行一词 |

未配置外部审核时走本地词表 + 基础规则（链接/联系方式拦截），只是兜底；
**正式上线务必接真实内容审核服务**。审核服务不可用时留言进入待审队列
（不公开、不丢弃），服务端每分钟自动重试，恢复后通过即公开。
IP 只以加盐哈希形式用于限频，不明文保存、不对外返回。

## 接口一览

- `GET /api/session` → `{userId, myScrollId}`
- `POST /api/scrolls` → 创建/取回我的卷（一人一卷）
- `GET /api/scrolls/:id` → 卷信息、角色、留言（含 pos）、落印、零点状态、底图意象 `scene`
- `POST /api/scrolls/:id/letters` → 留言/唱和（30 字、限频、审核、默认锚点）
- `POST /api/scrolls/:id/praise` → 赏印开关
- `POST /api/scrolls/:id/stamps` → 落印（禁区校验）
- `POST /api/scrolls/:id/save`、`GET /api/saved` → 我留过的卷
- `POST /api/scrolls/:id/zero-played` → 零点潮汐已播（按卷按访客一次）
- 卷主：`POST .../letters/:lid/pos|hide|delete`、`POST .../guestbook`、
  `POST .../recovery-code`（生成/重置恢复码，只展示一次）
- 底图意象搭建（卷主，访客/非卷主统一 404）：
  - `POST /api/scrolls/:id/scene/:entityId` → 保存被拖动的意象，
    body `{x, y, scale?}`（`0 ≤ x ≤ 4096`、`0 ≤ y ≤ 1462`，越界 400「位置超出卷面」；
    `scale` 夹到 0.6–1.6，省略则沿用已存缩放、新意象 1.0），或 `{reset:true}` 删掉该行归位；
    成功返回 `{"ok": true, "scene": {…该卷 scene 全量…}}`
  - `POST /api/scrolls/:id/scene/reset-all` → 清空该卷全部意象，返回 `{"ok": true, "scene": {}}`
- `POST /api/recover` → 凭恢复码找回卷（限频，成功轮换新码）
- 访客调用他人卷的卷主接口统一返回 404，不暴露卷是否存在

`scene` 字段形状：`{"<entityId>": {"x": 0, "y": 0, "scale": 1.0}, …}`，无记录时 `{}`；
只存被卷主拖动过的底图意象（表 `scene_entities`，旧库启动自动建表），未存 = 原图默认位。
`entityId` 仅校验格式 `^[a-z][a-z0-9_-]{0,39}$`（实体白名单待 P7 定），`reset-all` 为保留路径不作实体 id；
访客的 `GET` 也带 `scene`（看得到卷主摆好的山水，只能看不能写）。

部署提示：前面挂 HTTPS 反向代理（Caddy/Nginx）即可；分享海报二维码编码
当前域名下的卷链接，域名定了就能用。
