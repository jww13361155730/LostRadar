# 04 REST API 接口清单

- 版本：v1.3（阶段0 产出；2026-12-27 按审查意见修订 v1.1 见 `08-阶段0审查修订说明.md`；按复审决定修订 v1.2、第四轮小范围复审修订 v1.3 见 `09-阶段0复审决定与v1.2修订.md` 第 1~9 节与第 10 节）
- 基础地址（本机开发）：`http://127.0.0.1:8000`
- Android 模拟器访问地址：`http://10.0.2.2:8000`
- 业务接口前缀：`/api/v1`
- Swagger 文档：`http://127.0.0.1:8000/docs`

---

## 1. 通用约定

| 约定 | 内容 |
| --- | --- |
| 请求体 | JSON（`Content-Type: application/json`）；上传文件用 `multipart/form-data` |
| 认证 | 登录后把 token 放请求头：`Authorization: Bearer <access_token>` |
| 响应格式 | `{ "code": 0, "message": "success", "data": ... }`（旧接口 `/`、`/health` 除外，保持原样） |
| 分页参数 | `page`（默认 1）、`page_size`（默认 10，最大 50） |
| 分页响应 | `data: { items, total, page, page_size, total_pages }` |
| 时间格式 | ISO 字符串 `YYYY-MM-DDTHH:MM:SS` |
| 权限标记 | 「公开」= 无需登录；「登录」= 需要 token；「本人」= 需登录且操作自己的资源；「管理员」= 需要 `role=ADMIN` |

**错误码**：0 成功 / 1000 业务错误 / 1001 未登录或 token 无效 / 1002 无权限 / 1004 不存在 / 1005 冲突 / 1006 参数错误 / 1007 文件过大 / 2000 服务器错误 / **2001 服务繁忙（HTTP 503，SQLite 锁等待超时，v1.3 新增）**。

### 1.1 事务、并发与锁等待约定（v1.3 新增，与 02 文档 10.2 一致）

| # | 约定 | 接口层可见的行为 |
| --- | --- | --- |
| 1 | SQLite `busy_timeout` 默认 5000ms（配置项 `SQLITE_BUSY_TIMEOUT_MS`） | 写锁被占用时请求会等待，最多 5 秒 |
| 2 | 关键状态变更必须在**同一数据库事务**内完成（认领同意、确认归还、关闭/下架、禁用用户、审核通过/驳回；含对应的通知与审计写入） | 接口不会返回"状态改了但通知/审计没写"的半成品结果 |
| 3 | 更新一律带原状态条件并检查 `rowcount` | `rowcount` 不符 → 回滚 → **409**（`code=1005`，"状态已变化，请刷新后重试"） |
| 4 | 先读后写的流程用 `BEGIN IMMEDIATE` 取写锁，并**先读原始状态**再做一致性断言（如 `close_item_tx`：`PROCESSING` 物品必须恰好 1 条 `APPROVED` 认领） | 数据不一致 → 回滚 → **500**（`code=2000`），日志记诊断信息；**不发通知、不写审计** |
| 5 | 锁等待超过 `busy_timeout` 必须明确失败 | 回滚 → **503**（`code=2001`，"系统繁忙，请稍后重试"）；**不发通知、不写审计**；前端提示重试即可 |

> 本节是 04 文档所有"状态流转"说明的总前提：下文各接口里写的"同一事务""`rowcount=0` → 409"，都叠加了本节的事务范围、原状态断言与 503 语义。

---

## 2. 认证模块 `/api/v1/auth`

| 方法 | 路径 | 权限 | 说明 | 请求体 / 主要参数 |
| --- | --- | --- | --- | --- |
| POST | `/auth/register` | 公开 | 注册 | `{username, email, password, nickname?}` → 201 返回用户信息（不含密码） |
| POST | `/auth/login` | 公开 | 登录（用户名或邮箱） | `{account, password}` → 返回 `{access_token, token_type:"bearer", user, must_change_password}` |
| POST | `/auth/logout` | 登录 | 退出登录（语义接口，JWT 无状态） | 无 → 返回成功提示 |
| GET | `/auth/me` | 登录 | 获取当前用户信息 | → 用户对象（含 `role`、`status`、`avatar_url`、`must_change_password`） |
| PUT | `/auth/me` | 登录 | 修改个人资料 | `{nickname?, email?, phone?}` |
| PUT | `/auth/me/password` | 登录 | 修改密码 | `{old_password, new_password}` → 成功后将 `must_change_password` 置 0 并返回新 `access_token`（前端清除旧 token） |
| POST | `/auth/me/avatar` | 登录 | 上传头像 | `multipart: file` → 返回 `{avatar_url}` |

**注册请求示例**

```json
{ "username": "zhangsan", "email": "zhangsan@stu.edu.cn", "password": "abc12345", "nickname": "张三" }
```

**登录响应示例**

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "user": {
      "id": 2, "username": "zhangsan", "nickname": "张三",
      "email": "zhangsan@stu.edu.cn", "avatar_url": null,
      "phone": null, "role": "USER", "status": "ACTIVE"
    },
    "must_change_password": false
  }
}
```

> **初始密码强制修改（Q13 / 09 文档第 4 节）**：`must_change_password` 为 `true` 时（管理员初始账号），后端**默认拒绝**全部需要登录的接口，只按"HTTP 方法 + 完整路径"精确放行 3 个：
>
> | 方法 | 路径 |
> | --- | --- |
> | GET | `/api/v1/auth/me` |
> | PUT | `/api/v1/auth/me/password` |
> | POST | `/api/v1/auth/logout` |
>
> 其它需登录接口（**含本清单全部 21 个 `/admin/**` 接口**、`/me/*`、认领 8 个、通知 4 个、物品写操作/收藏/举报/关闭、`GET /users/me/stats`、`GET /home/matches` 等，共 49 个）一律返回 403（`code=1002`，`message="请先修改初始密码"`）。注意 `PUT /auth/me`（改资料）与 `POST /auth/me/avatar`（换头像）**不在**白名单，同样被拦截。公开接口携带该 token 时按游客处理（不返回 403，也不返回 `is_favorited`、`match_hint` 等个性化字段）。判别顺序：token 无效 401（`code=1001`）→ 账号被禁用 403（`code=1002`，"账号已被禁用"）→ 强制改密 403。拦截点在唯一依赖 `get_current_user` 内，`require_admin` 复用该依赖，因此**后续新增接口自动受保护**。前端登录成功后直接进入改密页，不提供"跳过"。初始密码由你本人运行 `scripts/init_admin.py` 设置，任何接口、日志、响应都不返回密码。

---

## 3. 用户模块 `/api/v1/users`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/users/{user_id}` | 公开 | 查看某用户的公开信息（仅 `id, nickname, avatar_url, created_at`，**不返回邮箱、手机号**） |
| GET | `/users/me/stats` | 登录 | 我的统计：发布数、已归还数、收到申请数、未读通知数 |

---

## 4. 分类模块 `/api/v1/categories`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/categories` | 公开 | 启用中的分类列表（含每个分类下的信息数量 `item_count`），按 `sort_order` 排序 |

---

## 5. 物品模块 `/api/v1/items`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/items` | 公开 | 列表 + 搜索 + 筛选 + 排序 + 分页（详见下表） |
| GET | `/items/{item_id}` | 公开 | 详情（浏览量 +1；含图片数组、发布者公开信息、是否已收藏、我的认领状态、派生字段 `match_hint`）。**可见性**：`PUBLISHED`/`PROCESSING`/`RETURNED` 任何人可访问；`PENDING`/`REJECTED`/`CLOSED` 仅发布者本人与管理员可访问，其他人 404 |
| POST | `/items` | 登录 | 发布信息 → 201，状态 `PENDING` |
| PUT | `/items/{item_id}` | 本人 | 编辑信息（仅 `PENDING`/`PUBLISHED` 且**无进行中认领** `PENDING`/`APPROVED`；`REJECTED` 编辑后重新提交 → `PENDING`；保存后一律回 `PENDING`；不满足条件 400） |
| DELETE | `/items/{item_id}` | 本人 | 删除信息（仅 `PENDING`/`REJECTED` 且**无任何认领记录、无举报记录**；否则 400 提示改用"关闭"） |
| POST | `/items/{item_id}/images` | 本人 | 上传图片（`multipart: files[]`，可多张，最多累计 5 张） |
| DELETE | `/items/{item_id}/images/{image_id}` | 本人 | 删除某张图片（同步删除磁盘文件） |
| GET | `/items/{item_id}/matches` | 公开 | 智能匹配推荐（`threshold_met` + `candidates`（分数/原因/对方摘要，最多 10 条）+ `disclaimer` 免责提示）。**只读推荐**：不改物品状态、不生成通知、不授予认领资格 |
| POST | `/items/{item_id}/favorite` | 登录 | 收藏 |
| DELETE | `/items/{item_id}/favorite` | 登录 | 取消收藏 |
| POST | `/items/{item_id}/reports` | 登录 | 举报该信息 |
| POST | `/items/{item_id}/close` | 本人 | 发布者关闭信息（**S-4 已确认**）：`PUBLISHED` 或 `PROCESSING` → `CLOSED`（可带 `{ "reason"?: "..." }`）；同一事务内：`PENDING` 认领 → `REJECTED` 并通知申请人；若原为 `PROCESSING`（"关闭（未完成交接）"），该 `APPROVED` 认领 → `CANCELLED`（原因"发布者关闭信息（未完成交接）"），申请人收到 `CLAIM_CANCELLED`。响应：`{ id, status: "CLOSED", cancelled_claim_id: 7 或 null, rejected_claim_count: 2 }`；与管理员下架共用同一事务函数（09 文档 2.5）。事务内先读 `orig_status` 再做一致性断言：`PROCESSING` 必须恰有 1 条 `APPROVED` 认领、`PUBLISHED` 必须 0 条；不满足 → 回滚 + 500（`code=2000`），**不发通知、不写审计**；锁等待超时 → 503（`code=2001`） |
| GET | `/me/items` | 登录 | 我的发布（参数：`item_type?`、`status?`、`page`、`page_size`） |
| GET | `/me/favorites` | 登录 | 我的收藏（分页） |
| GET | `/me/reports` | 登录 | 我提交的举报（分页） |

**`GET /api/v1/items` 查询参数**

| 参数 | 类型 | 说明 |
| --- | --- | --- |
| `keyword` | string | 标题或描述包含关键词 |
| `item_type` | `LOST` / `FOUND` | 信息类型 |
| `category_id` | int | 分类 |
| `location` | string | 地点模糊匹配 |
| `start_time` / `end_time` | datetime | 事件时间范围 |
| `sort` | `latest` / `oldest` / `event_time` | 默认 `latest`（发布时间倒序） |
| `page` / `page_size` | int | 分页 |

> 列表默认只返回 `PUBLISHED` / `PROCESSING` 状态的信息；`include_finished=true` 时增加 `RETURNED`；`PENDING`（审核中）、`REJECTED`（驳回）、`CLOSED`（关闭/下架）**永不**进入公开列表（自己的发布走 `/me/items` 可看全部状态）。

**发布请求示例**

```json
{
  "item_type": "LOST",
  "title": "黑色小米充电宝",
  "description": "10000mAh，背面有一道划痕，贴了一张蓝色贴纸",
  "category_id": 1,
  "location": "图书馆三楼自习区",
  "event_time": "2026-12-25T14:30:00",
  "contact": "微信 xiaoming_2026"
}
```

**列表响应 `data` 示例**

```json
{
  "items": [
    {
      "id": 12, "item_type": "LOST", "title": "黑色小米充电宝",
      "category": { "id": 1, "name": "电子设备", "icon": "devices" },
      "location": "图书馆三楼自习区",
      "event_time": "2026-12-25T14:30:00",
      "status": "PUBLISHED",
      "cover_image": "/uploads/items/2026/12/a1b2.jpg",
      "image_count": 2,
      "publisher": { "id": 2, "nickname": "张三", "avatar_url": null },
      "view_count": 15,
      "is_favorited": false,
      "created_at": "2026-12-25T15:00:00"
    }
  ],
  "total": 1, "page": 1, "page_size": 10, "total_pages": 1
}
```

**匹配结果响应示例**

```json
{
  "item_id": 12,
  "threshold_met": true,
  "disclaimer": "匹配分数仅为系统推荐依据，不代表物品已确认属于某人，认领请以发布者核实为准。",
  "candidates": [
    {
      "item": { "id": 31, "item_type": "FOUND", "title": "小米充电宝", "location": "图书馆二楼", "event_time": "2026-12-25T16:00:00", "cover_image": "..." },
      "score": 82,
      "reasons": ["分类相同：电子设备", "标题共同关键词：小米、充电宝", "地点相近：图书馆三楼 ↔ 图书馆二楼", "时间接近：相差 1 小时"]
    }
  ]
}
```

> **命名说明**：`GET /items/{item_id}/matches` 的响应字段固定为 **`candidates`**（匹配候选列表，最多 10 条），**不存在** `matches` 字段；`matches` 只用于 `/home/matches` 的接口路径与前端聚合数据（`HomeProvider.matches`），两者不是同一个东西，不要混用。

**图片上传限制**：单张 ≤5MB，格式 jpg/jpeg/png/webp，每件物品最多 5 张；返回 `{ "images": [{ "id": 3, "file_path": "/uploads/items/2026/12/xxx.jpg", "sort_order": 0 }] }`。

---

## 6. 认领模块 `/api/v1`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/items/{item_id}/claims` | 登录 | 提交认领申请 → 201 |
| GET | `/claims/{claim_id}` | 双方 | 查看单条申请（申请人本人 / 信息发布者；管理员不可见验证信息） |
| GET | `/me/claims` | 登录 | 我提交的认领申请（分页，可按 `status` 筛选；`status` 可取 5 种，含 `CANCELLED`，返回 `reject_reason` 终止原因、`handled_at`（发布者处理时间）与 `terminal_at`（进入终态时间，v1.3 新增）） |
| GET | `/me/claims/received` | 登录 | 我收到的认领申请（分页，可按 `status`、`item_id` 筛选，可筛 `CANCELLED`） |
| POST | `/claims/{claim_id}/approve` | 发布者 | 同意申请（物品 → `PROCESSING`，其他 PENDING 申请自动 REJECTED） |
| POST | `/claims/{claim_id}/reject` | 发布者 | 拒绝申请，`{ "reason": "描述的特征不符" }` |
| POST | `/claims/{claim_id}/withdraw` | 申请人 | 撤回自己的 PENDING 申请 |
| POST | `/claims/{claim_id}/complete` | 发布者 | 确认物品已归还（物品须为 `PROCESSING` 且该申请为 `APPROVED` → 物品 `RETURNED`，写 `returned_at`；物品已 `CLOSED` → 400，此时该申请已是 `CANCELLED`，错误信息"认领已终止/信息已关闭，无法确认归还"） |

**提交认领请求示例**

```json
{ "message": "这个充电宝是我上周五在图书馆三楼丢的", "verification_info": "背面左下角有一道 2cm 划痕，贴了蓝色柯南贴纸" }
```

**返回示例（发布者视角）**

```json
{
  "id": 7, "item_id": 12, "status": "PENDING",
  "item": { "id": 12, "title": "黑色小米充电宝", "item_type": "LOST", "status": "PUBLISHED" },
  "applicant": { "id": 5, "nickname": "李四", "avatar_url": null },
  "message": "这个充电宝是我上周五在图书馆三楼丢的",
  "verification_info": "背面左下角有一道 2cm 划痕，贴了蓝色柯南贴纸",
  "reject_reason": null, "created_at": "2026-12-26T10:00:00", "handled_at": null, "terminal_at": null
}
```

> **安全要点**：`verification_info` 只在"申请人本人"和"信息发布者"两种视角出现；`GET /me/claims/received`、`GET /claims/{id}` 返回前由服务层判断当前用户身份，不符合就不返回该字段（值置空或字段省略）。

> **时间字段（v1.3）**：认领响应含两个时间字段 —— `handled_at` = **发布者处理该申请的时间**（同意/拒绝时写入），`terminal_at` = **该申请进入终态（`REJECTED`/`WITHDRAWN`/`CANCELLED`）的时间**。`PENDING` 两者皆为 `null`；`APPROVED` 只有 `handled_at`（**不是终态**，`terminal_at` 为 `null`）；`WITHDRAWN` 只有 `terminal_at`；`CANCELLED` 两者都有（`handled_at` 为当初同意时间，`terminal_at` 为关闭/下架时间）。成功归还后认领仍为 `APPROVED`，归还时间看物品的 `returned_at`。

**状态流转与权限对照**

| 操作 | 要求当前状态 | 操作人 | 成功后状态变化 |
| --- | --- | --- | --- |
| 提交 | 物品 `PUBLISHED`；非本人发布；本人对该物品无 `PENDING`/`APPROVED` 申请 | 登录用户 | 新建 claim `PENDING`；物品**保持** `PUBLISHED` |
| 同意 | claim `PENDING`；物品 `PUBLISHED` | 信息发布者 | claim `APPROVED`（`handled_at`=现在、`terminal_at` 保持 `null`）；物品 `PROCESSING`；其他 PENDING → `REJECTED`（`handled_at`=`terminal_at`=现在） |
| 拒绝 | claim `PENDING` | 信息发布者 | claim `REJECTED` + 原因（`handled_at`=`terminal_at`=现在）；物品不变 |
| 撤回 | claim `PENDING` | 申请人 | claim `WITHDRAWN`（`terminal_at`=现在、`handled_at` 保持 `null`）；物品不变 |
| 再次申请 | 旧申请为 `REJECTED`/`WITHDRAWN`；物品仍 `PUBLISHED`；无进行中申请 | 登录用户 | 新建一条 claim `PENDING`（旧记录保留；两个时间字段均为 `null`） |
| 确认归还 | claim `APPROVED`；物品 `PROCESSING` | 信息发布者 | 物品 `RETURNED` + `returned_at`；claim 保持 `APPROVED`（`handled_at` 保留、`terminal_at` 仍 `null`）；物品已 `CLOSED` → 400 |
| 终止（系统） | claim `APPROVED`；物品 `PROCESSING` → `CLOSED`（发布者 `POST /items/{id}/close`、管理员 `takedown`/举报处理下架） | 系统（无独立接口） | claim → `CANCELLED` + 终止原因 + `terminal_at`（**`handled_at` 保留原同意时间**）；物品 `CLOSED`；申请人收到 `CLAIM_CANCELLED` |

> **并发与错误码**：以上流转全部采用"条件更新 + 检查影响行数"，同一事务内完成；若记录状态已被其他请求改变（`rowcount=0`）→ 回滚并返回 409（`code=1005`，"状态已变化，请刷新后重试"）。先读后写的流程用 `BEGIN IMMEDIATE` 取写锁；**锁等待超过 `busy_timeout`（默认 5000ms）→ 回滚并返回 503（`code=2001`），不发通知、不写审计**（见 §1.1 与 02 文档 10.2）。唯一索引 `uq_claims_active`、`uq_claims_one_approved` 与状态机规则一致（详见 08 文档第 4 节）。物品已 `CLOSED` 时确认归还 → 400（"信息已关闭，无法确认归还"）。
>
> **认领状态共 5 种**：`PENDING`/`APPROVED`/`REJECTED`/`WITHDRAWN`/`CANCELLED`（v1.2 新增）。**没有任何"取消认领/终止认领"的接口**：`CANCELLED` 只能由"物品 `PROCESSING` → `CLOSED`"的同事务派生（统一事务见 09 文档 2.5）；时间字段语义见上方"时间字段（v1.3）"与 09 文档 10.1。8 条数据不变式 + 时间断言 T1~T3 见 01 文档 5.4 与 09 文档 2.7。

---

## 7. 通知模块 `/api/v1/notifications`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/notifications` | 登录 | 通知列表（分页；`unread_only=true/false`；`type` 可选筛选） |
| GET | `/notifications/unread-count` | 登录 | `{ "unread_count": 3 }`（底部导航红点用） |
| POST | `/notifications/{notification_id}/read` | 本人 | 标记单条已读 |
| POST | `/notifications/read-all` | 登录 | 全部标记已读 → 返回 `{ "updated": 5 }` |

---

## 8. 举报模块 `/api/v1`

（提交见 5 节 `POST /items/{item_id}/reports`，列表见 `GET /me/reports`）

```json
{ "reason": "FAKE", "description": "描述中的物品信息与图片明显不符" }
```

同一用户对同一信息只能举报一次（重复提交返回 409）。不能举报自己发布的信息（400）；只能举报公开可见（`PUBLISHED`/`PROCESSING`）的信息，否则 404。

> 说明：举报功能**没有独立模块接口**——提交是 §5 的 `POST /items/{item_id}/reports`、列表是 §5 的 `GET /me/reports`、管理端是 §11.3 的 3 个接口。因此第 13 节汇总表**不单列"举报"行**（v1.1 曾单列并导致重复计数，见 09 文档 5.3）。

---

## 9. 公告模块 `/api/v1/announcements`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/announcements` | 公开 | 已发布公告列表（置顶优先，分页） |
| GET | `/announcements/{announcement_id}` | 公开 | 公告详情 |

---

## 10. 首页模块 `/api/v1/home`

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/home/overview` | 公开 | 首页聚合数据（见下） |
| GET | `/home/matches` | 登录 | 基于"我发布的信息"计算的推荐匹配（取分数最高的若干条，带对应物品与原因） |

**`GET /home/overview` 响应 `data` 示例**

```json
{
  "stats": { "lost_count": 18, "found_count": 12, "returned_count": 7 },
  "categories": [
    { "id": 1, "name": "电子设备", "icon": "devices", "item_count": 9 }
  ],
  "latest_items": [
    { "id": 40, "item_type": "FOUND", "title": "黑色雨伞", "location": "一食堂门口", "cover_image": "..." }
  ],
  "announcements": [
    { "id": 1, "title": "欢迎使用 LostRadar", "is_pinned": true, "published_at": "2026-12-20T09:00:00" }
  ]
}
```

> 说明：`latest_items` 取最近 6 条 `PUBLISHED`/`PROCESSING` 的信息；`stats` 统计口径见需求文档 FR-02-01。

---

## 11. 管理端接口 `/api/v1/admin`（全部要求 `role=ADMIN`）

### 11.1 用户管理

| 方法 | 路径 | 说明 | 参数/请求体 |
| --- | --- | --- | --- |
| GET | `/admin/users` | 用户列表 | `keyword?`（用户名/邮箱/昵称）、`role?`、`status?`、分页 |
| GET | `/admin/users/{user_id}` | 用户详情 | 含发布数、认领数等统计 |
| PUT | `/admin/users/{user_id}/status` | 禁用/启用 | `{ "status": "DISABLED" \| "ACTIVE" }`（不能禁用自己；不能使系统没有启用的管理员；**禁用时同事务把该用户所有 `PENDING` 认领置为 `WITHDRAWN`（原因"账号已被禁用"，写 `terminal_at`，`handled_at` 保持 `null`）并通知对应物品发布者**，其已 `APPROVED` 的认领**不撤回**（物品保持 `PROCESSING`，待发布者关闭或管理员下架后变 `CANCELLED`）；其已发布的物品不自动下架；若其物品处于 `PROCESSING`，需管理员另行下架或解禁，见 07 风险 R17） |
| PUT | `/admin/users/{user_id}/role` | 设置角色 | `{ "role": "ADMIN" \| "USER" }`（不能降级自己） |

### 11.2 信息管理与审核

| 方法 | 路径 | 说明 | 参数/请求体 |
| --- | --- | --- | --- |
| GET | `/admin/items` | 信息列表（可按状态/类型/关键词/分类筛选） | `status?`、`item_type?`、`keyword?`、`category_id?`、分页 |
| POST | `/admin/items/{item_id}/approve` | 审核通过（`PENDING` → `PUBLISHED`） | — |
| POST | `/admin/items/{item_id}/reject` | 审核驳回（`PENDING` → `REJECTED`） | `{ "reason": "必填" }` |
| POST | `/admin/items/{item_id}/takedown` | 违规下架（`PUBLISHED`/`PROCESSING` → `CLOSED`） | `{ "reason": "必填" }`；同事务：所有 `PENDING` 认领置为 `REJECTED`（原因"信息已被管理员下架"）并通知申请人；若原为 `PROCESSING`，把该 `APPROVED` 认领置为 `CANCELLED`（原因"信息已被管理员下架"），申请人收到 `CLAIM_CANCELLED`、发布者收到 `ITEM_STATUS_CHANGED`，之后无法"确认归还"；与 `POST /items/{id}/close` 共用同一事务函数（09 文档 2.5）。响应同 close：`{ id, status: "CLOSED", cancelled_claim_id, rejected_claim_count }`；一致性断言与 503 语义同 close |

> 审核通过/驳回/下架都会写 `audit_logs` 并给发布者发 `ITEM_STATUS_CHANGED` 通知。**权限边界**：管理员不能同意/拒绝认领、不能确认归还、不能编辑或删除他人信息，`/admin` 下没有任何返回认领数据（尤其 `verification_info`）的接口；管理员自己发布的信息须由另一名管理员审核。

### 11.3 举报管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/reports` | 举报列表（`status?`、分页），含被举报信息摘要与举报人 |
| POST | `/admin/reports/{report_id}/resolve` | 处理举报：`{ "action": "takedown" \| "ignore", "note": "..." }`；`takedown` 会**复用下架事务**关闭该信息（`PENDING` 认领 → `REJECTED`；若物品为 `PROCESSING` 则 `APPROVED` 认领 → `CANCELLED` 并通知申请人；见 09 文档 2.5） |
| POST | `/admin/reports/{report_id}/dismiss` | 忽略举报：`{ "note": "..." }` |

### 11.4 分类管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/categories` | 全部分类（含停用的，含 `item_count`） |
| POST | `/admin/categories` | 新增：`{ name, icon?, description?, sort_order? }` |
| PUT | `/admin/categories/{category_id}` | 编辑：`{ name?, icon?, description?, sort_order?, is_active? }` |
| DELETE | `/admin/categories/{category_id}` | 删除（有物品关联时返回 400，提示改用停用） |

### 11.5 公告管理

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/announcements` | 公告列表（含草稿） |
| POST | `/admin/announcements` | 新增：`{ title, content, is_pinned?, is_published? }` |
| PUT | `/admin/announcements/{announcement_id}` | 编辑 |
| DELETE | `/admin/announcements/{announcement_id}` | 删除 |

### 11.6 统计与日志

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/statistics` | 数据统计（见下方示例） |
| GET | `/admin/audit-logs` | 操作日志（`action?`、`target_type?`、`operator_id?`、`page`、`page_size`） |

**`GET /admin/statistics` 响应 `data` 示例**

```json
{
  "users": { "total": 56, "active": 54, "disabled": 2, "admins": 1 },
  "items": { "total": 120, "pending": 5, "published": 90, "processing": 4, "returned": 15, "closed": 4, "rejected": 2, "lost": 70, "found": 50 },
  "claims": { "total": 34, "pending": 6, "approved": 10, "rejected": 12, "withdrawn": 4, "cancelled": 2, "approval_rate": 0.42 },
  "reports": { "total": 8, "pending": 2, "resolved": 5, "dismissed": 1 },
  "trend_last_7_days": [
    { "date": "2026-12-21", "items_published": 4 },
    { "date": "2026-12-22", "items_published": 6 }
  ]
}
```

---

## 12. 保留的原有接口（不修改返回格式）

| 方法 | 路径 | 说明 | 返回 |
| --- | --- | --- | --- |
| GET | `/` | 欢迎接口 | `{"message": "Welcome to LostRadar API", "status": "running"}` |
| GET | `/health` | 健康检查 | `{"status": "healthy", "service": "LostRadar Backend"}` |

静态文件：`GET /uploads/{path}`（由 StaticFiles 提供，无需登录，仅读取 `UPLOAD_DIR` 内文件）。

### 12.1 健康检查接口（`/api/v1/health`，阶段1 实现，v1.2 补入本清单）

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | 公开 | 服务自检，返回统一格式 `{code:0, message:"success", data:{...}}` |
| GET | `/api/v1/health/db` | 公开 | 数据库连通性自检：执行 `SELECT 1` 并返回结果 |

> 这两个接口此前只写在 06 文档阶段1 的验收标准里、未列入本清单（v1.1 汇总漏计 2 个），v1.2 补入并计入总数（见 09 文档 5.3 的 E3）。

### 12.2 `claims` 统计口径（补充说明，对应 §11.6 的 `GET /admin/statistics`）

`claims` 现在有 5 种状态计数（v1.2 增加 `cancelled`）：

- `total` = `pending + approved + rejected + withdrawn + cancelled`（示例：6+10+12+4+2 = 34）；
- `approval_rate = approved ÷ (approved + rejected + cancelled)`（示例：10 ÷ (10+12+2) ≈ 0.42）；不含 `PENDING`（尚未处理）与 `WITHDRAWN`（申请人自行撤回）；
- 口径不受 v1.3 时间字段拆分影响：统计按 `status` 计数，不使用 `handled_at` / `terminal_at`；`approved` 内既有"处理中（物品 `PROCESSING`）"也有"已归还（物品 `RETURNED`）"，因为认领都还是 `APPROVED`。

---

## 13. 接口数量与权限汇总

| 模块 | 接口数 | 公开 | 登录 | 本人/双方 | 管理员 |
| --- | --- | --- | --- | --- | --- |
| 认证 auth | 7 | 2 | 5 | — | — |
| 用户 users | 2 | 1 | 1 | — | — |
| 分类 categories | 1 | 1 | — | — | — |
| 物品 items / me | 15 | 3 | 7 | 5 | — |
| 认领 claims / me | 8 | — | 3 | 5 | — |
| 通知 notifications | 4 | — | 3 | 1 | — |
| 公告 announcements | 2 | 2 | — | — | — |
| 首页 home | 2 | 1 | 1 | — | — |
| 管理端 admin | 21 | — | — | — | 21 |
| 健康检查 health | 2 | 2 | — | — | — |
| **合计** | **64** | **12** | **20** | **11** | **21** |

> **统计范围（v1.2 写明）**：只统计 `/api/v1` 前缀下按"方法 + 路径"去重的接口；**不含** `GET /`、`GET /health`（§12 保留的原有接口）、`GET /uploads/{path}`（静态文件）、`/docs`、`/redoc`、`/openapi.json`。校验：12 + 20 + 11 + 21 = 64；逐模块 7+2+1+15+8+4+2+2+21+2 = 64。

> **计数说明（v1.2 重算，取代 v1.1 的 63）**：
> 1. **举报没有独立接口**，v1.1 汇总表把 `POST /items/{item_id}/reports` 在"物品 15"里算过一次、又在"举报 1（提交）"里算了第二次 → 删除"举报"行；
> 2. "通知 notifications" 4 个是 **登录 3 + 本人 1**（`POST /notifications/{notification_id}/read` 为"本人"），v1.1 误写为"登录 4"；
> 3. 健康检查 `GET /api/v1/health`、`GET /api/v1/health/db`（阶段1 实现）此前只写在 06 文档，v1.2 补入 §12.1 并计入总数；
> 4. 逐项明细（64 条，编号 1~64）见 `09-阶段0复审决定与v1.2修订.md` 第 5.2 节；**后续新增/删除接口必须同步本表**。

> 阶段1~6 按上述清单逐个实现，每个模块实现后都补上 pytest 接口测试（阶段6 统一补齐管理员相关测试）。


