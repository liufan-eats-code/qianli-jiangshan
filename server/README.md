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
服务端只存 SHA-256。无注册、无门槛；换设备或清缓存即失去原卷（卷还在，
但找不回卷主身份）。上线前请在页面上明示这一点。

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `PORT` | 8787 | 监听端口 |
| `QIANLI_DB` | `server/qianli.db` | SQLite 路径，部署时放持久卷并定期备份 |
| `QIANLI_SITE` | `../site` | 前端目录 |
| `DAILY_LIMIT` | 3 | 每访客每卷每日留言上限（唱和计入，卷主不限） |
| `MODERATION_URL` | 无 | 外部内容审核接口：`POST {text}` → `{ok: bool}` |
| `MODERATION_KEY` | 无 | 审核接口 Bearer key（只放服务端环境，勿进仓库） |
| `BLOCK_WORDS_FILE` | `server/block_words.txt` | 本地敏感词表，一行一词 |

未配置外部审核时走本地词表 + 基础规则（链接/联系方式拦截），只是兜底；
**正式上线务必接真实内容审核服务**，审核故障时服务端拒绝留言（不放行）。

## 接口一览

- `GET /api/session` → `{userId, myScrollId}`
- `POST /api/scrolls` → 创建/取回我的卷（一人一卷）
- `GET /api/scrolls/:id` → 卷信息、角色、留言（含 pos）、落印、零点状态
- `POST /api/scrolls/:id/letters` → 留言/唱和（30 字、限频、审核、默认锚点）
- `POST /api/scrolls/:id/praise` → 赏印开关
- `POST /api/scrolls/:id/stamps` → 落印（禁区校验）
- `POST /api/scrolls/:id/save`、`GET /api/saved` → 我留过的卷
- `POST /api/scrolls/:id/zero-played` → 零点潮汐已播（按卷按访客一次）
- 卷主：`POST .../letters/:lid/pos|hide|delete`、`POST .../guestbook`

部署提示：前面挂 HTTPS 反向代理（Caddy/Nginx）即可；分享海报二维码编码
当前域名下的卷链接，域名定了就能用。
