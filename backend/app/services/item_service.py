"""物品服务：发布、编辑、删除、列表筛选分页、详情、图片管理（依据 docs/01 FR-03、docs/04 §5）。

分层约定：
- 业务规则（谁能改、什么状态能改、分类是否可用、图片数量上限）全部在这里判断；
- 路由层只做参数解析与响应包装；
- 写操作由本层 ``commit``，失败抛 ``AppException`` 子类，由全局异常处理器统一转格式。

阶段3 的特殊说明：
- ``claims`` / ``reports`` 表要到阶段4 / 阶段6 才创建，删除与编辑前用"表存在才检查"的方式判断，
  这样本阶段不依赖尚未建的表，阶段4 建表后同一段代码自动生效；
- 收藏（``favorites``）与匹配（``match_hint``）同样属于后续阶段，响应里先返回稳定的空值。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, inspect, or_, select, text, update
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.constants import (
    CLAIM_STATUS_APPROVED,
    CLAIM_STATUS_PENDING,
    ITEM_STATUS_PENDING,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_REJECTED,
    ITEM_STATUS_RETURNED,
)
from app.core.exceptions import BusinessError, NotFoundError, PermissionDeniedError
from app.models.category import Category
from app.models.item import Item
from app.models.item_image import ItemImage
from app.models.user import User
from app.schemas.item import ItemCreateRequest, ItemUpdateRequest
from app.services import image_service

# 详情页对所有人可见的状态（PENDING/REJECTED/CLOSED 只有发布者本人与管理员能看）
DETAIL_PUBLIC_STATUSES = (
    ITEM_STATUS_PUBLISHED,
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_RETURNED,
)
# 公开列表默认状态；include_finished=true 时再增加 RETURNED
PUBLIC_LIST_STATUSES = (ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING)
# 编辑时视为"进行中"的认领状态
ACTIVE_CLAIM_STATUSES = (CLAIM_STATUS_PENDING, CLAIM_STATUS_APPROVED)


# --------------------------------------------------------------------------- 内部工具
def _table_exists(db: Session, table_name: str) -> bool:
    return inspect(db.get_bind()).has_table(table_name)


def _count_related_rows(
    db: Session, table_name: str, item_id: int, statuses: tuple[str, ...] | None = None
) -> int:
    """统计某张关联表里属于该物品的行数（表未创建时返回 0）。

    ``table_name`` / ``statuses`` 只来自本模块常量，不接收外部输入，因此可以安全拼进 SQL。
    """
    if not _table_exists(db, table_name):
        return 0
    sql = f"SELECT COUNT(*) FROM {table_name} WHERE item_id = :item_id"
    if statuses:
        status_sql = ", ".join(f"'{status}'" for status in statuses)
        sql += f" AND status IN ({status_sql})"
    return int(db.execute(text(sql), {"item_id": item_id}).scalar() or 0)


def _has_active_claims(db: Session, item_id: int) -> bool:
    return _count_related_rows(db, "claims", item_id, ACTIVE_CLAIM_STATUSES) > 0


def _has_any_claims_or_reports(db: Session, item_id: int) -> bool:
    return _count_related_rows(db, "claims", item_id) > 0 or _count_related_rows(
        db, "reports", item_id
    ) > 0


def _with_relations():
    """统一的物品查询：预加载分类、发布者、图片，避免列表页 N+1。"""
    return select(Item).options(
        selectinload(Item.category),
        selectinload(Item.publisher),
        selectinload(Item.images),
    )


def _get_item_or_404(db: Session, item_id: int) -> Item:
    item = db.scalar(_with_relations().where(Item.id == item_id))
    if item is None:
        raise NotFoundError("信息不存在")
    return item


def _ensure_owner(item: Item, user: User) -> None:
    if item.user_id != user.id:
        raise PermissionDeniedError("无权操作他人发布的信息")


def _ensure_category_usable(db: Session, category_id: int) -> Category:
    """分类必须存在且启用；不满足返回 400（不是 404，避免暴露分类表内部情况）。"""
    category = db.get(Category, category_id)
    if category is None or not category.is_active:
        raise BusinessError("分类不存在或已停用")
    return category


def _file_size(relative_url: str) -> int:
    """把 ``/uploads/items/...`` 转成磁盘路径并读取真实大小（读取失败记 0，不影响上传）。"""
    suffix = relative_url[len(image_service.UPLOADS_URL_PREFIX) :]
    try:
        return (settings.upload_path / suffix).stat().st_size
    except OSError:
        return 0


def _paginate(total: int, page_size: int) -> int:
    return (total + page_size - 1) // page_size if total else 0


# --------------------------------------------------------------------------- 发布 / 编辑 / 删除
def create_item(db: Session, user: User, payload: ItemCreateRequest) -> Item:
    """发布信息：分类必须可用；状态固定为 PENDING（等待管理员审核）。"""
    _ensure_category_usable(db, payload.category_id)
    now = datetime.now()
    item = Item(
        item_type=payload.item_type,
        title=payload.title,
        description=payload.description,
        category_id=payload.category_id,
        user_id=user.id,
        location=payload.location,
        event_time=payload.event_time,
        contact=payload.contact,
        status=ITEM_STATUS_PENDING,
        view_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_item(db: Session, user: User, item_id: int, payload: ItemUpdateRequest) -> Item:
    """编辑信息：本人 + PENDING/PUBLISHED/REJECTED + 无进行中认领；保存后一律回到 PENDING。"""
    item = _get_item_or_404(db, item_id)
    _ensure_owner(item, user)
    if item.status not in (ITEM_STATUS_PENDING, ITEM_STATUS_PUBLISHED, ITEM_STATUS_REJECTED):
        raise BusinessError("当前状态不允许编辑（仅待审核、已发布、已驳回可编辑）")
    if _has_active_claims(db, item_id):
        raise BusinessError("该信息存在进行中的认领申请，无法编辑")

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "category_id" in changes:
        _ensure_category_usable(db, changes["category_id"])
    for field, value in changes.items():
        setattr(item, field, value)

    item.status = ITEM_STATUS_PENDING
    item.reject_reason = None  # 编辑重提后旧的驳回原因不再适用
    item.updated_at = datetime.now()
    db.commit()
    db.refresh(item)
    return item


def delete_item(db: Session, user: User, item_id: int) -> None:
    """删除信息：本人 + PENDING/REJECTED + 无任何认领/举报记录；同时删磁盘图片。"""
    item = _get_item_or_404(db, item_id)
    _ensure_owner(item, user)
    if item.status not in (ITEM_STATUS_PENDING, ITEM_STATUS_REJECTED):
        raise BusinessError("仅待审核或已驳回的信息可以删除")
    if _has_any_claims_or_reports(db, item_id):
        raise BusinessError("该信息存在认领或举报记录，无法删除，可关闭信息")

    file_paths = [image.file_path for image in item.images]
    db.delete(item)  # item_images 由 ORM 级联删除（外键也是 CASCADE）
    db.commit()
    for path in file_paths:
        image_service.delete_image(path)


# --------------------------------------------------------------------------- 查询
def list_public_items(
    db: Session,
    *,
    keyword: str | None,
    item_type: str | None,
    category_id: int | None,
    location: str | None,
    start_time: datetime | None,
    end_time: datetime | None,
    sort: str,
    include_finished: bool,
    page: int,
    page_size: int,
) -> tuple[list[Item], int]:
    """公开列表：默认只含 PUBLISHED/PROCESSING；include_finished 时增加 RETURNED。"""
    statuses = list(PUBLIC_LIST_STATUSES)
    if include_finished:
        statuses.append(ITEM_STATUS_RETURNED)

    conditions = [Item.status.in_(statuses)]
    if keyword:
        like = f"%{keyword.strip()}%"
        conditions.append(or_(Item.title.ilike(like), Item.description.ilike(like)))
    if item_type:
        conditions.append(Item.item_type == item_type)
    if category_id:
        conditions.append(Item.category_id == category_id)
    if location:
        conditions.append(Item.location.ilike(f"%{location.strip()}%"))
    if start_time:
        conditions.append(Item.event_time >= start_time)
    if end_time:
        conditions.append(Item.event_time <= end_time)

    total = int(
        db.execute(select(func.count()).select_from(Item).where(*conditions)).scalar() or 0
    )

    if sort == "oldest":
        order_by = (Item.created_at.asc(), Item.id.asc())
    elif sort == "event_time":
        order_by = (Item.event_time.desc(), Item.id.desc())
    else:  # latest（默认）
        order_by = (Item.created_at.desc(), Item.id.desc())

    items = list(
        db.scalars(
            _with_relations()
            .where(*conditions)
            .order_by(*order_by)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return items, total


def list_my_items(
    db: Session,
    user: User,
    *,
    item_type: str | None,
    status: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Item], int]:
    """我的发布：返回自己全部状态的信息（含 PENDING/REJECTED/CLOSED）。"""
    conditions = [Item.user_id == user.id]
    if item_type:
        conditions.append(Item.item_type == item_type)
    if status:
        conditions.append(Item.status == status)

    total = int(
        db.execute(select(func.count()).select_from(Item).where(*conditions)).scalar() or 0
    )
    items = list(
        db.scalars(
            _with_relations()
            .where(*conditions)
            .order_by(Item.created_at.desc(), Item.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return items, total


def total_pages(total: int, page_size: int) -> int:
    """分页总页数（``total=0`` 时为 0；列表接口与测试共用）。"""
    return _paginate(total, page_size)


def public_stats(db: Session) -> dict[str, int]:
    """首页统计（FR-02-01 口径）：寻物/招领计 ``PUBLISHED``/``PROCESSING``/``RETURNED``；归还只计 ``RETURNED``。"""
    counted_statuses = (
        ITEM_STATUS_PUBLISHED,
        ITEM_STATUS_PROCESSING,
        ITEM_STATUS_RETURNED,
    )
    rows = db.execute(
        select(Item.item_type, func.count(Item.id))
        .where(Item.status.in_(counted_statuses))
        .group_by(Item.item_type)
    ).all()
    counts = {item_type: int(count) for item_type, count in rows}
    returned_count = int(
        db.execute(
            select(func.count()).select_from(Item).where(Item.status == ITEM_STATUS_RETURNED)
        ).scalar()
        or 0
    )
    return {
        "lost_count": counts.get("LOST", 0),
        "found_count": counts.get("FOUND", 0),
        "returned_count": returned_count,
    }


def latest_public_items(db: Session, limit: int = 6) -> list[Item]:
    """首页"最新发布"：最近若干条 ``PUBLISHED``/``PROCESSING``。"""
    return list(
        db.scalars(
            _with_relations()
            .where(Item.status.in_(PUBLIC_LIST_STATUSES))
            .order_by(Item.created_at.desc(), Item.id.desc())
            .limit(limit)
        ).all()
    )


def get_item_for_viewer(db: Session, item_id: int, viewer: User | None) -> Item:
    """按可见性取物品（不加浏览量）：不可见状态对非发布者/非管理员返回 404。"""
    item = _get_item_or_404(db, item_id)
    if item.status not in DETAIL_PUBLIC_STATUSES:
        is_owner = viewer is not None and viewer.id == item.user_id
        is_admin = viewer is not None and viewer.is_admin
        if not is_owner and not is_admin:
            raise NotFoundError("信息不存在")
    return item


def get_item_detail(db: Session, item_id: int, viewer: User | None) -> Item:
    """详情：不可见状态对非发布者/非管理员返回 404；可见则浏览量 +1。"""
    item = get_item_for_viewer(db, item_id, viewer)
    # 用显式 UPDATE 自增，并显式写回 updated_at：避免触发表级 onupdate 把"浏览"当成"内容更新"
    db.execute(
        update(Item)
        .where(Item.id == item_id)
        .values(view_count=Item.view_count + 1, updated_at=Item.updated_at)
    )
    db.commit()
    db.refresh(item)
    return item


# --------------------------------------------------------------------------- 图片
def add_item_images(db: Session, user: User, item_id: int, files: list) -> list[ItemImage]:
    """上传图片：本人 + 累计不超过 ``MAX_ITEM_IMAGES`` 张；单张校验由 image_service 完成。"""
    item = _get_item_or_404(db, item_id)
    _ensure_owner(item, user)

    existing = list(
        db.scalars(
            select(ItemImage)
            .where(ItemImage.item_id == item_id)
            .order_by(ItemImage.sort_order)
        ).all()
    )
    if len(existing) + len(files) > settings.MAX_ITEM_IMAGES:
        raise BusinessError(f"每件物品最多 {settings.MAX_ITEM_IMAGES} 张图片")
    if not files:
        raise BusinessError("请选择要上传的图片")

    now = datetime.now()
    start_order = (existing[-1].sort_order + 1) if existing else 0
    saved_paths: list[str] = []
    records: list[ItemImage] = []
    try:
        for offset, upload in enumerate(files):
            path = image_service.save_image(
                upload, subdir="items", max_size_mb=settings.MAX_UPLOAD_SIZE_MB
            )
            saved_paths.append(path)
            records.append(
                ItemImage(
                    item_id=item.id,
                    file_path=path,
                    original_name=(upload.filename or "")[:255] or None,
                    file_size=_file_size(path),
                    sort_order=start_order + offset,
                    created_at=now,
                )
            )
    except BaseException:
        # 任意一张失败：把本次已落盘的文件清掉，避免磁盘残留孤儿图片
        for path in saved_paths:
            image_service.delete_image(path)
        raise

    db.add_all(records)
    db.commit()
    for record in records:
        db.refresh(record)
    return records


def delete_item_image(db: Session, user: User, item_id: int, image_id: int) -> list[ItemImage]:
    """删除某张图片（同时删磁盘文件），返回剩余图片列表。"""
    item = _get_item_or_404(db, item_id)
    _ensure_owner(item, user)
    image = db.get(ItemImage, image_id)
    if image is None or image.item_id != item.id:
        raise NotFoundError("图片不存在")

    path = image.file_path
    db.delete(image)
    db.commit()
    image_service.delete_image(path)

    return list(
        db.scalars(
            select(ItemImage)
            .where(ItemImage.item_id == item_id)
            .order_by(ItemImage.sort_order)
        ).all()
    )


__all__ = [
    "add_item_images",
    "create_item",
    "delete_item",
    "delete_item_image",
    "get_item_detail",
    "get_item_for_viewer",
    "latest_public_items",
    "list_my_items",
    "list_public_items",
    "public_stats",
    "total_pages",
    "update_item",
]
