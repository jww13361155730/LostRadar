"""全局常量：业务码、状态、角色、分页与上传限制（依据 docs/02 §5、docs/03）。

**约定**：数据库里存字符串常量（`VARCHAR`），Python 侧只从本模块取值；
后续阶段的 ORM 模型 CHECK 约束与 Service 判断必须用**同一份常量**，
避免出现"数据库允许、代码禁止"或相反的情况（见 docs/08 第 125 行一致性要点）。
"""
from __future__ import annotations

# --------------------------------------------------------------------------- 业务码（docs/02 §5）
CODE_SUCCESS = 0
CODE_BUSINESS_ERROR = 1000  # 400 业务规则不满足
CODE_UNAUTHORIZED = 1001  # 401 未登录 / token 无效或过期
CODE_FORBIDDEN = 1002  # 403 无权限 / 账号被禁用 / 需先改初始密码
CODE_NOT_FOUND = 1004  # 404 资源不存在
CODE_CONFLICT = 1005  # 409 冲突
CODE_VALIDATION_ERROR = 1006  # 422 参数校验失败
CODE_FILE_TOO_LARGE = 1007  # 413 上传文件过大
CODE_INTERNAL_ERROR = 2000  # 500 服务器内部错误（含数据一致性断言失败）
CODE_SERVICE_BUSY = 2001  # 503 SQLite 锁等待超时

# --------------------------------------------------------------------------- 用户
ROLE_USER = "USER"
ROLE_ADMIN = "ADMIN"
ROLES = (ROLE_USER, ROLE_ADMIN)

USER_STATUS_ACTIVE = "ACTIVE"
USER_STATUS_DISABLED = "DISABLED"
USER_STATUSES = (USER_STATUS_ACTIVE, USER_STATUS_DISABLED)

# 强制改密期间唯一放行的 3 个接口（docs/09 §4.1：按"方法 + 完整路径"精确匹配，不用前缀匹配）
PWD_CHANGE_WHITELIST = frozenset(
    {
        ("GET", "/api/v1/auth/me"),
        ("PUT", "/api/v1/auth/me/password"),
        ("POST", "/api/v1/auth/logout"),
    }
)

# --------------------------------------------------------------------------- 物品
ITEM_TYPE_LOST = "LOST"
ITEM_TYPE_FOUND = "FOUND"
ITEM_TYPES = (ITEM_TYPE_LOST, ITEM_TYPE_FOUND)

ITEM_STATUS_PENDING = "PENDING"
ITEM_STATUS_PUBLISHED = "PUBLISHED"
ITEM_STATUS_PROCESSING = "PROCESSING"
ITEM_STATUS_RETURNED = "RETURNED"
ITEM_STATUS_CLOSED = "CLOSED"
ITEM_STATUS_REJECTED = "REJECTED"
ITEM_STATUSES = (
    ITEM_STATUS_PENDING,
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_RETURNED,
    ITEM_STATUS_CLOSED,
    ITEM_STATUS_REJECTED,
)

# --------------------------------------------------------------------------- 认领
CLAIM_STATUS_PENDING = "PENDING"
CLAIM_STATUS_APPROVED = "APPROVED"
CLAIM_STATUS_REJECTED = "REJECTED"
CLAIM_STATUS_WITHDRAWN = "WITHDRAWN"
CLAIM_STATUS_CANCELLED = "CANCELLED"
CLAIM_STATUSES = (
    CLAIM_STATUS_PENDING,
    CLAIM_STATUS_APPROVED,
    CLAIM_STATUS_REJECTED,
    CLAIM_STATUS_WITHDRAWN,
    CLAIM_STATUS_CANCELLED,
)

# --------------------------------------------------------------------------- 通知
NOTIFICATION_CLAIM_RECEIVED = "CLAIM_RECEIVED"
NOTIFICATION_CLAIM_APPROVED = "CLAIM_APPROVED"
NOTIFICATION_CLAIM_REJECTED = "CLAIM_REJECTED"
NOTIFICATION_CLAIM_WITHDRAWN = "CLAIM_WITHDRAWN"
NOTIFICATION_CLAIM_CANCELLED = "CLAIM_CANCELLED"
NOTIFICATION_ITEM_STATUS_CHANGED = "ITEM_STATUS_CHANGED"
NOTIFICATION_SYSTEM = "SYSTEM"
NOTIFICATION_TYPES = (
    NOTIFICATION_CLAIM_RECEIVED,
    NOTIFICATION_CLAIM_APPROVED,
    NOTIFICATION_CLAIM_REJECTED,
    NOTIFICATION_CLAIM_WITHDRAWN,
    NOTIFICATION_CLAIM_CANCELLED,
    NOTIFICATION_ITEM_STATUS_CHANGED,
    NOTIFICATION_SYSTEM,
)

# --------------------------------------------------------------------------- 举报
REPORT_STATUS_PENDING = "PENDING"
REPORT_STATUS_RESOLVED = "RESOLVED"
REPORT_STATUS_DISMISSED = "DISMISSED"
REPORT_STATUSES = (REPORT_STATUS_PENDING, REPORT_STATUS_RESOLVED, REPORT_STATUS_DISMISSED)

# --------------------------------------------------------------------------- 分页与上传
DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 50

ALLOWED_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

# --------------------------------------------------------------------------- 其他
DEFAULT_MATCH_SCORE_THRESHOLD = 60
