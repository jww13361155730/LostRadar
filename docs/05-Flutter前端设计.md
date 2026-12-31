# 05 Flutter 前端设计

- 版本：v1.3（阶段0 产出；2026-12-27 按审查意见修订 v1.1 见 `08-阶段0审查修订说明.md`；按复审决定修订 v1.2、第四轮小范围复审修订 v1.3 见 `09-阶段0复审决定与v1.2修订.md` 第 1~9 节与第 10 节）
- 状态：**`frontend/` 目录目前为空，尚未 `flutter create`，阶段5 由你手动执行初始化命令**

---

## 1. 技术选型与依赖（计划加入 `pubspec.yaml`）

| 依赖 | 用途 | 必要性 |
| --- | --- | --- |
| `provider` | 状态管理（ChangeNotifier） | 必须 |
| `dio` | HTTP 请求库，支持拦截器 | 必须 |
| `shared_preferences` | 本地存 token 与用户信息（登录态持久化） | 必须 |
| `image_picker` | 从相册选图（头像、物品图片） | 必须 |
| `intl` | 日期时间格式化（"3 小时前"） | 必须 |
| `cached_network_image` | 网络图片的**内存 + 磁盘缓存**：列表/详情重复展示同一张图时不重复下载；提供 `placeholder`（加载占位）与 `errorWidget`（失败占位）；列表滚动、页面重建不会闪白 | **已确认引入（Q11）**。非功能必需（用 `Image.network` 也能显示），但校园网环境图片加载慢，体验提升明显，且包体积小、维护活跃 |
| `go_router` | 声明式路由 | **第一版不引入**，用 `Navigator` + 路由表 |

> 原则：只装必须的包，不用大型框架（Bloc/Riverpod/GetX 全部不引入），降低学习成本。

---

## 2. 前端目录结构

```text
frontend/
└── lib/
    ├── main.dart                     入口：初始化 Provider、主题、路由
    ├── app.dart                      MaterialApp 配置
    ├── core/
    │   ├── constants/                app_colors.dart / app_sizes.dart / api_endpoints.dart
    │   ├── theme/app_theme.dart      ThemeData（颜色、文字、按钮、输入框、卡片）
    │   ├── network/
    │   │   ├── api_client.dart       dio 单例 + 拦截器
    │   │   ├── api_exception.dart    统一异常类型
    │   │   └── api_response.dart     统一响应解析（code/message/data）
    │   ├── storage/local_storage.dart  SharedPreferences 封装
    │   └── routes/app_routes.dart    路由名称与路由表
    ├── models/
    │   ├── user.dart / category.dart / item.dart / item_image.dart
    │   ├── claim.dart / notification.dart / report.dart
    │   ├── announcement.dart / match_result.dart / page_result.dart
    ├── services/
    │   ├── auth_service.dart / user_service.dart / item_service.dart
    │   ├── claim_service.dart / notification_service.dart
    │   ├── favorite_service.dart / report_service.dart
    │   ├── announcement_service.dart / home_service.dart / admin_service.dart
    ├── providers/
    │   ├── auth_provider.dart / home_provider.dart
    │   ├── item_provider.dart        列表/搜索/筛选状态
    │   ├── notification_provider.dart 未读数、列表
    │   └── admin_provider.dart
    ├── widgets/
    │   ├── app_button.dart / app_text_field.dart / app_snackbar.dart
    │   ├── item_card.dart / status_chip.dart / category_avatar.dart
    │   ├── match_card.dart / confirm_dialog.dart
    │   └── empty_state.dart / loading_view.dart / error_view.dart
    └── features/
        ├── splash/                   1. 启动页
        ├── auth/                     2. 登录页  3. 注册页
        ├── home/                     4. 首页
        ├── items/                    5/6. 列表页  7. 搜索页  8. 详情页
        │                             9. 发布页 10. 编辑页 11. 认领申请页
        ├── profile/                  12. 我的发布 13. 我的认领 15. 收藏
        │                             16. 个人中心 17. 资料编辑
        ├── notifications/            14. 消息通知页
        └── admin/                    18. 管理员页面（Tab 容器 + 各管理列表）
```

---

## 3. 底部导航与路由

### 3.1 底部导航（5 个 Tab，登录后可见）

| 序号 | Tab | 图标 | 对应页面 |
| --- | --- | --- | --- |
| 1 | 首页 | `home` | `HomePage` |
| 2 | 寻物 | `search` | `ItemListPage`（顶部可切换"寻物 / 招领"分段） |
| 3 | 发布 | `add_circle` | 中间凸起按钮 → `PublishItemPage`（全屏页，不占 Tab 状态） |
| 4 | 消息 | `notifications` | `NotificationsPage`（角标显示未读数） |
| 5 | 我的 | `person` | `ProfilePage` |

- 用 `Scaffold + BottomNavigationBar + IndexedStack` 保存各 Tab 页面状态。
- 未登录时点击"发布/消息/我的"→ 提示并跳转登录页。
- 首页额外提供"招领"快捷入口 → `ItemListPage(initialType: FOUND)`。

### 3.2 路由表（`AppRoutes`）

| 路由名 | 页面 | 参数 |
| --- | --- | --- |
| `/` | SplashPage | — |
| `/login` | LoginPage | — |
| `/register` | RegisterPage | — |
| `/auth/change-password` | ChangePasswordPage（也被"初始密码强制修改"复用） | `forced?` |
| `/main` | MainShell（底部导航容器） | `initialTab?` |
| `/items/list` | ItemListPage | `itemType?`、`categoryId?` |
| `/items/search` | SearchPage | `keyword?` |
| `/items/detail` | ItemDetailPage | `itemId` |
| `/items/publish` | PublishItemPage | `itemType?` |
| `/items/edit` | EditItemPage | `itemId` |
| `/claims/create` | ClaimFormPage | `itemId` |
| `/me/items` | MyItemsPage | `itemType?` |
| `/me/claims` | MyClaimsPage | `tab: submitted/received` |
| `/me/favorites` | FavoritesPage | — |
| `/me/profile-edit` | EditProfilePage | — |
| `/notifications` | NotificationsPage | — |
| `/announcements/detail` | AnnouncementDetailPage | `announcementId` |
| `/admin` | AdminHomePage | — |

---

## 4. 页面清单（18 个必需页面 + 附属页面）

| # | 页面 | 核心内容 | 主要交互 | 状态处理 |
| --- | --- | --- | --- | --- |
| 1 | 启动页 Splash | Logo、应用名、加载动画 | 检查本地 token → 调 `/auth/me` 校验 → 进首页；无 token 可"游客浏览"；**若 `must_change_password=true` → 强制进 `/auth/change-password?forced=1`** | 加载态 |
| 2 | 登录页 | 账号、密码（可切换明文）、登录按钮、去注册 | 表单校验 → 登录 → 存 token → 跳首页；**登录响应 `must_change_password=true` 时直接跳强制改密页（无跳过）** | 提交中 loading、错误提示 |
| 3 | 注册页 | 用户名、邮箱、密码、确认密码、昵称 | 校验格式与密码一致 → 注册 → 跳登录/自动登录 | 逐项错误提示 |
| 4 | 首页 | 问候语 + 搜索入口；统计三卡片；分类横向列表；寻物/招领快捷入口；最新发布；公告条；可能匹配区块（登录后） | 点击跳转、下拉刷新 | 加载骨架、空态、错误重试 |
| 5 | 寻物列表页 | "寻物/招领"分段；分类/排序筛选条；物品卡片流；分页 | 切类型、筛选、下拉刷新、上拉加载、进详情 | 空态、加载、加载更多失败 |
| 6 | 招领列表页 | 与 #5 同页，`itemType=FOUND` | 同上 | 同上 |
| 7 | 搜索结果页 | 搜索框、类型分段（全部/寻物/招领）、分类 chips、排序下拉、筛选弹层（地点模糊匹配 + 事件时间范围）；结果列表 | 输入搜索、应用/清空筛选 | 无结果提示、错误重试 |
| 8 | 物品详情页 | 图片轮播（无图占位）、标题、状态与类型标签、分类、地点、时间、描述、联系方式、发布者、浏览量；底部操作栏（收藏/认领/编辑/删除/举报，**发布者本人且状态为 `PUBLISHED`/`PROCESSING` 时额外显示"关闭信息"**）；可能匹配区块 | 收藏切换、去认领、编辑、删除（二次确认）、举报（选原因弹窗）、**关闭信息（二次确认；物品为 `PROCESSING` 时文案提示"当前有已同意的认领，关闭后该认领将变为已终止且不可恢复"）** | 加载、失败、无权限提示 |
| 9 | 发布信息页 | 类型分段、名称、分类下拉、描述、地点、时间选择器、联系方式、图片选择（≤5 张可删预览） | 前端校验、选图、提交 → 提示"已提交，等待审核" | 提交中禁用、上传失败重试 |
| 10 | 编辑信息页 | 同发布页表单，预填旧数据 | 保存、删图、加图 | 同上 |
| 11 | 认领申请页 | 物品摘要卡、认领说明输入、特征验证信息输入（标注"仅发布者可见"） | 校验（说明≥20 字、验证信息≥10 字）、提交 | 结果提示（成功/重复申请/状态不允许） |
| 12 | 我的发布 | 状态筛选 Tab（全部/待审核/已发布/处理中/已归还/已关闭/已驳回） | 进详情、编辑、删除（二次确认）、关闭信息（`PUBLISHED`/`PROCESSING`，二次确认）、被驳回显示驳回原因、已关闭显示关闭/下架原因（`reject_reason`） | 空态、加载、错误 |
| 13 | 我的认领 | Tab：我提交的（`PENDING` 可撤回）、我收到的（`PENDING` 可同意/拒绝，`APPROVED` 可确认归还）；状态筛选含"已终止"；`CANCELLED` 卡片显示"已终止"标签 + 终止原因（`reject_reason`），不显示"确认归还/撤回/拒绝"按钮；**时间显示（v1.3）**：`PENDING` 显示提交时间（`created_at`）；`APPROVED` 显示 `handled_at`（同意时间），若所属物品已 `RETURNED` 则标签显示"已通过（已归还）"并显示 `items.returned_at`；`CANCELLED` 显示 `terminal_at`（终止时间） | 同意、拒绝（填原因）、撤回、确认归还，均二次确认 | 空态、操作结果提示 |
| 14 | 消息通知页 | 通知列表（未读加粗 + 红点）、"全部已读"、类型筛选（含 `CLAIM_CANCELLED`：认领被终止） | 点击标已读并跳转关联物品、下拉刷新 | 空态、加载、错误 |
| 15 | 收藏页 | 收藏的物品卡片列表 | 取消收藏、进详情 | 空态、加载 |
| 16 | 个人中心页 | 头像、昵称、角色标识；统计行（发布数/归还数/收到申请数）；功能入口（我的寻物/招领/认领/收到的申请/收藏/通知/编辑资料/修改密码/管理员后台/退出登录） | 跳转、退出登录二次确认 | 登录失效自动回登录页 |
| 17 | 个人资料编辑页 | 头像（点击更换）、昵称、邮箱、手机号、改密码入口 | 保存资料、选头像预览后上传 | 校验错误、上传失败提示 |
| 18 | 管理员页面 | 顶部统计卡片；入口：用户管理、信息审核（角标显示待审核数）、举报处理、分类管理、公告管理、操作日志 | 通过/驳回/下架、禁用用户、设角色、处理举报、增删改分类与公告 | 各列表均有加载/空/错误态 |

附属页面：公告详情页、修改密码页（也可做弹窗；`forced=1` 时即"初始密码强制修改"页，无跳过按钮、无返回键退出）、举报弹窗。

---

## 5. 主题与视觉规范

### 5.1 颜色系统（`AppColors`）

| 名称 | 色值 | 用途 |
| --- | --- | --- |
| `primary` | `#2563EB` 蓝 | 主按钮、选中态、链接 |
| `primaryLight` | `#DBEAFE` | 标签浅底、选中背景 |
| `secondary` | `#F59E0B` 琥珀 | 招领（FOUND）标识、提醒 |
| `success` | `#10B981` 绿 | 已归还、通过、成功提示 |
| `danger` | `#EF4444` 红 | 驳回、删除、未读红点、错误 |
| `warning` | `#F97316` | 待审核、处理中 |
| `textPrimary` | `#111827` | 主文字 |
| `textSecondary` | `#6B7280` | 次要文字 |
| `background` | `#F5F7FA` | 页面底色 |
| `surface` | `#FFFFFF` | 卡片底色 |
| `border` | `#E5E7EB` | 分割线、输入框边框 |

### 5.2 字号与间距（`AppSizes`）

- 字号：标题 20 / 小标题 16 / 正文 14 / 辅助 12；标题 `FontWeight.w600`。
- 间距：4 / 8 / 12 / 16 / 24（统一 8 的倍数）。
- 圆角：卡片 12、按钮 10、输入框 10、标签 999（胶囊形）。
- 按钮高 48：主按钮蓝底白字，次按钮描边蓝字，禁用灰。
- 输入框统一 `OutlineInputBorder`，左侧图标，错误时下方红字。
- 卡片：白底 + 圆角 12 + 轻微阴影 + 内边距 12；列表左右 padding 16。

### 5.3 状态标签配色

| 状态 | 配色 |
| --- | --- |
| `PENDING` 待审核 | 橙浅底 / 橙字 |
| `PUBLISHED` 已发布 | 蓝浅底 / 蓝字 |
| 可能匹配（**派生徽标** `match_hint.has_match`，不是物品状态） | 紫浅底 / 紫字 |
| `PROCESSING` 处理中 | 琥珀浅底 / 琥珀字 |
| `RETURNED` 已归还 | 绿浅底 / 绿字 |
| `CLOSED` 已关闭 | 灰浅底 / 灰字 |
| `REJECTED` 已驳回 | 红浅底 / 红字 |

**认领申请状态标签（用于"我的认领""我收到的"）**

| 认领状态 | 标签文字 | 配色 |
| --- | --- | --- |
| `PENDING` | 待处理 | 橙浅底 / 橙字 |
| `APPROVED` | 已通过（所属物品已 `RETURNED` 时显示"已通过（已归还）"） | 绿浅底 / 绿字 |
| `REJECTED` | 已拒绝 | 红浅底 / 红字 |
| `WITHDRAWN` | 已撤回 | 灰浅底 / 灰字 |
| `CANCELLED` | **已终止**（v1.2 新增；卡片附终止原因） | 深灰浅底 / 深灰字 |

> **认领时间字段（v1.3）**：后端返回 `handled_at`（发布者处理时间）与 `terminal_at`（进入终态时间）。卡片显示规则：`PENDING` → `created_at`；`APPROVED` → `handled_at`（物品已 `RETURNED` 时再显示 `items.returned_at`，标签为"已通过（已归还）"）；`REJECTED` → `terminal_at`；`WITHDRAWN` → `terminal_at`（`handled_at` 为空属正常）；`CANCELLED` → `terminal_at` + `reject_reason`。**前端不得假设 `APPROVED` 有 `terminal_at`**（它没有，且 `APPROVED` 不是终态）。

---

## 6. 状态管理设计（Provider）

| Provider | 持有状态 | 主要方法 |
| --- | --- | --- |
| `AuthProvider` | `token`、`currentUser`、`isLoggedIn`、`isLoading` | `init()`（启动恢复登录态）、`login()`、`register()`、`logout()`、`updateProfile()`、`uploadAvatar()`、`changePassword()` |
| `HomeProvider` | `overview`、`matches`、`isLoading`、`error` | `loadHome()`、`loadMatches()` |
| `ItemProvider` | `items`、`total`、`page`、`hasMore`、`filter`、`isLoading`、`isLoadingMore`、`error` | `loadList(reset)`、`updateFilter()`、`loadMore()`、`toggleFavorite()` |
| `NotificationProvider` | `notifications`、`unreadCount` | `loadList()`、`loadUnreadCount()`、`markRead()`、`markAllRead()` |
| `AdminProvider` | 管理列表与统计 | `loadStatistics()`、`loadPendingItems()`、`approve()`、`reject()`、`takedown()` 等 |

约定：
- 页面用 `context.watch<T>()` 读取需要自动刷新的状态，用 `context.read<T>()` 只调方法。
- 每个异步方法统一 `isLoading = true → try → catch → finally`，错误存 `error` 并在页面展示 `ErrorView`。
- token 统一走 `LocalStorage`，不放到其他全局变量里。

---

## 7. 网络层设计

- `ApiClient`：单例 `Dio`，`baseUrl = http://10.0.2.2:8000/api/v1`（真机改为电脑局域网 IP）。
- 请求拦截器：自动从 `LocalStorage` 取 token 加 `Authorization: Bearer <token>`。
- 响应拦截器：
  1. 解析 `{code, message, data}`；
  2. `code == 0` → 返回 `data`；
  3. 否则抛 `ApiException(code, message)`；
  4. HTTP 401 → 清本地 token 并让 `AuthProvider` 回登录页。
- 图片 URL：后端返回相对路径，用 `ApiEndpoints.resolveMediaUrl(path)` 拼成 `http://10.0.2.2:8000/uploads/...`。
- 超时：连接 10s、接收 20s；上传接口单独 60s。

---

## 8. 登录态持久化与启动流程

```text
App 启动
 → SplashPage
 → AuthProvider.init()
     → LocalStorage 读 token
     → 无 token：显示"游客浏览""去登录"按钮
     → 有 token：GET /auth/me
          → 成功：写入 currentUser；若 mustChangePassword == true → 进入 /auth/change-password?forced=1，否则进入 /main
          → 401：清除 token，进入登录页
```

`LocalStorage` 只存 `access_token` 与（可选的）`user_json`，**不存密码**。

---

## 9. 图片选择与上传流程

1. 发布页点"添加图片" → `ImagePicker().pickMultiImage()`，最多 5 张。
2. 前端先检查大小（≤5MB）与数量，超限立即提示。
3. 提交顺序：先 `POST /items` 创建信息 → 拿到 `item_id` → 逐张 `POST /items/{id}/images`（`MultipartFile`）→ 全部成功提示"发布成功，等待审核"。
4. 失败处理：信息已创建但图片失败时提示"信息已提交，N 张图片上传失败，可在编辑页补传"。
5. 头像：`POST /auth/me/avatar` 单独上传，成功后刷新 `AuthProvider.currentUser.avatarUrl`。

### 9.1 图片展示三态（`lib/widgets/item_cover.dart`）

列表卡片、详情页封面与多图画廊统一由 `ItemCover` 渲染，三种状态严格区分、互不冒充：

| 状态 | 触发条件 | 展示 |
| --- | --- | --- |
| 有真实图片 | `imageUrl` 非空且加载成功 | `CachedNetworkImage` 正常显示，`BoxFit.cover` |
| 没有图片 | `imageUrl` 为空（该物品确实没有上传图片） | 按分类绘制的本地插画：柔和渐变底 + 半透明装饰圆 + 分类图标，而不是灰色占位块 |
| 加载失败 | URL 非空但请求失败 | 灰底 + 破图图标 + 文案"图片加载失败，点击重试"，点击后 `CachedNetworkImage.evictFromCache` 并递增重建 key 重新请求 |

关键约束：**加载失败不得退化成"没有图片"的插画**，否则会把网络或磁盘问题掩盖成"该物品没有图片"，用户无从发现和补救。加载中在插画上叠一个细进度圈，避免闪灰。

插画配色按 `categories.icon` 取：`devices` 蓝、`badge` 紫、`wallet` 橙、`menu_book` 绿、`checkroom` 粉；分类信息缺失时（首页"最新发布"只返回精简字段）按 `LOST`/`FOUND` 兜底选图标。

---

## 10. 空态 / 加载态 / 错误态 / 表单校验规范

| 场景 | 统一做法 |
| --- | --- |
| 加载中 | 首次加载 `LoadingView`（转圈 + 文案）；加载更多用底部小转圈 |
| 空数据 | `EmptyState(icon, title, subtitle, action?)`，如"还没有发布过信息 / 去发布" |
| 错误 | `ErrorView(message, onRetry)`，带"重试"按钮 |
| 重要操作 | `ConfirmDialog`：删除信息、删除图片、拒绝认领、撤回申请、确认归还、关闭信息（`PROCESSING` 时提示会终止已同意的认领）、下架信息、禁用用户 |
| 表单校验 | 前端即时校验（必填/长度/格式）+ 后端错误再展示，错误显示在对应输入框下方 |
| 提交按钮 | 提交中 loading 且禁用，防重复提交 |
| 成功反馈 | `AppSnackbar.success("发布成功，等待审核")` |
| 无权限 | 403 提示"无权执行该操作"并返回上一页 |

---

## 11. 屏幕适配

- 使用 `SafeArea`；列表页支持 `RefreshIndicator` 下拉刷新。
- 卡片内用 `Expanded`/`Flexible` 防小屏溢出（按 360×640 校验）。
- 图片统一 `BoxFit.cover`，固定高 120 或 `AspectRatio(16/9)`。
- 长文本 `maxLines + TextOverflow.ellipsis`。
- 表单页用 `SingleChildScrollView`，避免键盘遮挡输入框。

---

## 12. Flutter 初始化命令（阶段5 前请你手动执行）

```powershell
cd E:\projects\LostRadar
flutter create --org com.lostradar --project-name lostradar --platforms android frontend
```

说明：
- **本命令只由你本人在终端执行（Q9 已确认）；我不会执行 `flutter create`，也不会擅自初始化或改动前端项目。**
- `--project-name lostradar`：Dart 包名（必须全小写）。
- `--org com.lostradar`：包名前缀，生成 Android 包名 `com.lostradar.lostradar`。
- `--platforms android`：只生成 Android 平台代码，减少无关文件。
- 命令在**当前为空的 `frontend/` 内**生成文件，不会覆盖已有内容；执行后请把终端输出反馈给我。
- 如果你还想生成 Windows 桌面端方便快速调试，可改为 `--platforms android,windows`（默认只做 android，见 Q9）。

**Android 模拟器联网注意（初始化后我会处理）**：
- `AndroidManifest.xml` 加 `<uses-permission android:name="android.permission.INTERNET"/>`；
- 开发期允许明文 HTTP：`android:usesCleartextTraffic="true"`（仅调试用，正式应上 HTTPS）；
- 模拟器访问宿主机用 `http://10.0.2.2:8000`（`127.0.0.1` 在模拟器里指模拟器自己，连不上电脑）。


