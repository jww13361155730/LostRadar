"""首页路由（依据 docs/04 §10、docs/01 FR-02）。

- ``GET /api/v1/home/overview``：公开聚合数据（统计 / 分类 / 最新 6 条 / 公告）；
- ``GET /api/v1/home/matches``：登录用户的"可能匹配"（基于我发布的信息，只读推荐）。

公告表到阶段6 才创建：未创建时 ``announcements`` 返回空数组（与阶段3 "表存在才检查"一致）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.api.v1.items import item_summary
from app.core.dependencies import get_current_user, get_db
from app.core.response import success_body
from app.models.user import User
from app.services import category_service, item_service, match_service

router = APIRouter(prefix="/home", tags=["首页"])


def _latest_announcements(db: Session, limit: int = 3) -> list[dict]:
    """置顶优先的已发布公告（``announcements`` 表未创建时返回空列表）。"""
    if not inspect(db.get_bind()).has_table("announcements"):
        return []
    rows = db.execute(
        text(
            "SELECT id, title, is_pinned, published_at FROM announcements "
            "WHERE is_published = 1 ORDER BY is_pinned DESC, published_at DESC, id DESC "
            "LIMIT :limit"
        ),
        {"limit": limit},
    ).all()
    return [
        {
            "id": row.id,
            "title": row.title,
            "is_pinned": bool(row.is_pinned),
            "published_at": row.published_at,
        }
        for row in rows
    ]


@router.get("/overview", summary="首页聚合数据")
def read_overview(db: Session = Depends(get_db)) -> dict:
    latest = item_service.latest_public_items(db)
    data = {
        "stats": item_service.public_stats(db),
        "categories": [
            category.model_dump() for category in category_service.list_active_categories(db)
        ],
        "latest_items": [
            {
                "id": item.id,
                "item_type": item.item_type,
                "title": item.title,
                "location": item.location,
                "cover_image": item.images[0].file_path if item.images else None,
            }
            for item in latest
        ],
        "announcements": _latest_announcements(db),
    }
    return success_body(data)


@router.get("/matches", summary="可能匹配的信息（基于我发布的信息）")
def read_home_matches(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    pairs = match_service.user_match_feed(db, user.id)
    data = {
        "disclaimer": match_service.DISCLAIMER,
        "matches": [
            {
                "source_item": {
                    "id": source.id,
                    "title": source.title,
                    "item_type": source.item_type,
                },
                "candidate": item_summary(match.item).model_dump(mode="json"),
                "score": match.score,
                "reasons": match.reasons,
            }
            for source, match in pairs
        ],
    }
    return success_body(data)


__all__ = ["router"]
