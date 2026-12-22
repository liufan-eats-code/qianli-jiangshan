# 千里江山·新年题跋 — 每人一卷模型（第一阶段设计）

日期：2026-12-22。状态：待用户确认身份方式后进入第二阶段（完整代码）。

核心变化：不再所有人共用一幅卷；每人拥有一幅自己摆放的卷，访客通过 `/?s=scrollId` 进入，只能留言与查看。“所有人看到同一幅卷”“位置由 ID 全局决定”作废。底图、图层、呼吸、禁区规则沿用上一版（用户本版参数：bg.webp 2172×724、每卷 31 个锚位 + 拖尾续纸；与 v5 交接包的 4096×1462、72 条/段不一致，第二阶段以用户最新代码包为准同步）。

## 一、数据模型

### users（身份）
| 字段 | 说明 |
|---|---|
| id | 主键 |
| provider | wechat / phone / device |
| provider_uid | openid（或 unionid）/ 手机号哈希 / 设备标识，唯一索引 (provider, provider_uid) |
| nickname / avatar_url | 展示用，可空 |
| created_at / last_seen_at | |

### scrolls（卷）
| 字段 | 说明 |
|---|---|
| id（scrollId） | 公开标识，12 位以上不可猜随机串，用于 `/?s=` |
| owner_id | → users，一人一卷（MVP 唯一约束） |
| title | 卷名，默认「某某的千里江山」，卷主可改 |
| guestbook_open | 留言入口开关，卷主控制 |
| status | active / frozen（违规冻结） |
| version | 乐观锁，摆放写 pos 时校验 |
| created_at / updated_at | |

### elements（意象：卷内摆放物）
| 字段 | 说明 |
|---|---|
| id | 主键 |
| scroll_id | → scrolls |
| kind | boat / tree / pavilion / stele（+ 自留素材种类） |
| source | guest（访客留言生成）/ owner（卷主自留） |
| letter_id | → letters，访客元素必填，自留元素为空 |
| segment_idx | 续纸段号，按卷独立编号，从 0 起 |
| anchor_idx | 本卷本段锚点序号；默认位置由留言 ID 在本卷内决定 |
| pos_x / pos_y | 段内归一化坐标 0–1；卷主拖动后写入，只属于本卷 |
| pos_custom | 是否被卷主拖动过 |
| z / scale / flip | 图层与呼吸参数沿用上一版 |
| hidden | 卷主隐藏（不删留言本体） |
| created_at / updated_at | |

容量：每段 31 个锚位，留言元素与自留元素共用；满段后开新段（续纸）。服务端校验 pos 不落禁区（红日/雁阵/白鹿）。

### letters（留言）
| 字段 | 说明 |
|---|---|
| id | 主键；默认锚点由它在本卷内派生 |
| scroll_id | → scrolls |
| author_id | → users（访客或卷主） |
| element_id | → elements，顶层留言 1:1；唱和为空 |
| text | ≤30 字 |
| signature | 署名，可空（同样过审核） |
| status | pending / approved / rejected / hidden / deleted |
| moderation | 审核结果 JSON（服务商、结论、时间），不下发前端 |
| created_at | 限频按 Asia/Shanghai 自然日统计 |

限频：每访客每卷每日 ≤3 条（可调），唱和计入；pending 与 approved 都计数，防刷。审核通过后才生成/显示元素。

### praises（赏印）
| 字段 | 说明 |
|---|---|
| id | 主键 |
| scroll_id / letter_id | 作用于本卷内容 |
| user_id | 赏印人 |
| created_at | 唯一约束 (letter_id, user_id)，再点取消 |

### replies（唱和）
| 字段 | 说明 |
|---|---|
| id | 主键 |
| scroll_id | 本卷内唱和 |
| parent_letter_id | 被唱和的留言 |
| author_id / text / status / moderation / created_at | 同 letters，计入访客每日 3 条 |

### visits（访问 / 我留过的卷 / 零点）
| 字段 | 说明 |
|---|---|
| scroll_id / user_id | 唯一约束一对 |
| first_seen_at / last_seen_at / visit_count | 访问记录 |
| saved_at | 非空 = 已存入「我留过的卷」 |
| zero_tide_played_at | 2027-01-01 00:00 后该访客首次打开本卷播放金色潮汐后写入，之后不再播；卷主对自己的卷同样一行记录 |

## 二、页面与路由

| 路由 | 页面 | 说明 |
|---|---|---|
| `/` | 入口 | 已登录 → 我的卷；未登录 → 身份登录/领卷页 |
| `/?s=scrollId` | 卷页 | 卷主与访客同一页面，按 session 判定角色：卷主可拖动/隐藏/删除/开关留言/海报；访客可留言/赏印/唱和/存入我留过的卷 |
| `/mine` | 我的卷 | 卷主管理：留言列表（隐藏/删除）、开关、分享链接与海报 |
| `/saved` | 我留过的卷 | 回访列表，按最近访问排序 |
| `/poster?s=scrollId` | 分享海报 | canvas 生成，含真实卷链接二维码；元旦后卷主版带当年元旦版式 |
| `/auth/callback` | 身份回调 | 微信授权或验证码登录回跳 |

前端 Api 保持现有形状（list/create/praise/stamps/addStamp），内部自动带当前 scrollId；卷主操作（move/hide/delete/toggleGuestbook）为向后兼容的新增方法，不改旧签名。

## 三、功能分级

### MVP（元旦前必须上线，今天 12-22，剩 10 天）
- 身份登录 + 一人一卷 + `/?s=` 分享链接
- 访客留言（30 字、每日 3 条、内容审核后显示）+ 默认锚点落位
- 卷主拖动摆放（pos 落库、禁区校验）、隐藏/删除留言、留言开关
- 赏印、卷内唱和
- 分享海报 + 真实链接二维码（需先升级二维码容量，现占位串上限 17 字节）
- 零点金色潮汐按卷按访客只播一次
- 「我留过的卷」存入与回访
- 满 31 锚位时的明确提示（续纸未上前先不丢留言：进待摆放队列或提示卷主）

### 可延后
- 拖尾续纸多段（MVP 先单段 + 满员策略，元旦后补）
- 跨卷唱和、寻宝、夜灯/落雪等氛围功能
- 卷主自留素材盘扩充、自定义印章图上传（需图片审核）
- 新留言通知（微信模板消息/订阅消息）、访问统计面板
- 一人多卷、卷转让/协作摆放

## 四、待确认（最关键 1 个）

身份方式：
- A 微信网页授权（推荐，分享即社交，需公众号或开放平台资质）
- B 手机号验证码
- C 匿名设备标识（无门槛，换设备即丢卷）
