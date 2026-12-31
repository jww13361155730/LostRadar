"""智能匹配服务（依据 docs/01 FR-05、docs/04 §5、docs/08 §2.1）。

**这是"本地规则打分"，不调用任何外部 API，也不读写任何业务状态**：
- 只在**相反类型**（``LOST`` ↔ ``FOUND``）之间比较；
- 只比较仍处于 ``PUBLISHED`` / ``PROCESSING`` 的信息（``PENDING``/``REJECTED``/``CLOSED``/``RETURNED`` 不参与）；
- 分数 ≥ 阈值（``settings.MATCH_SCORE_THRESHOLD``，默认 60）只表示"存在候选匹配"，
  由派生字段 ``match_hint`` 表达，**不落库、不改物品状态、不发通知、不授予认领资格**。

打分维度（总分 100，与需求文档一致）：

| 维度 | 分值 | 计算方式 |
| --- | --- | --- |
| 分类相同 | 30 | ``category_id`` 相同得满 30，否则 0 |
| 标题相似 | 25 | 标题关键词命中率（命中词数 / 较短标题词数） |
| 描述相似 | 20 | 描述关键词命中率 |
| 地点相似 | 15 | 地点完全一致得 15，否则按关键词命中率给分 |
| 时间接近 | 10 | ≤1 天 10 / ≤3 天 8 / ≤7 天 5 / ≤30 天 2 / 更久 0 |

中文分词不引入第三方库：按标点/空白切分，连续中文再取 **2 字滑窗**，并过滤停用词。
"""
from __future__ import annotations

import re
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.constants import (
    ITEM_STATUS_PROCESSING,
    ITEM_STATUS_PUBLISHED,
    ITEM_TYPE_FOUND,
    ITEM_TYPE_LOST,
)
from app.models.item import Item
from app.schemas.item import MatchHint

DISCLAIMER = "匹配分数仅为系统推荐依据，不代表物品已确认属于某人，认领请以发布者核实为准。"

MAX_CANDIDATES = 10
MAX_SCAN_ROWS = 500  # 单次匹配最多扫描的候选行数（校园场景数据量小，够用且可控）

WEIGHT_CATEGORY = 30
WEIGHT_TITLE = 25
WEIGHT_DESCRIPTION = 20
WEIGHT_LOCATION = 15
MAX_TIME_SCORE = 10

SPLIT_PATTERN = re.compile(r"[^\w\u4e00-\u9fff]+")
CJK_PATTERN = re.compile(r"[\u4e00-\u9fff]")

# 常见无意义词（第一版只做最少量过滤，目的只是减少"的/了/我"这类噪声）
STOPWORDS = frozenset(
    {
        "的", "了", "是", "在", "我", "你", "他", "她", "它", "们", "和", "与", "就", "都",
        "也", "还", "很", "把", "被", "这", "那", "有", "没", "没有", "一个", "一", "不",
        "上", "下", "里", "中", "个", "吗", "呢", "吧", "啊", "请", "帮忙", "今天", "昨天",
    }
)

SECONDS_PER_HOUR = 3600
SECONDS_PER_DAY = 86400


class MatchResult(NamedTuple):
    """一条匹配结果（对方物品 + 分数 + 可读原因）。"""

    item: Item
    score: int
    reasons: list[str]


# --------------------------------------------------------------------------- 关键词
def tokenize(text: str) -> set[str]:
    """把一段文字切成关键词集合（英文/数字按整词，中文按 2 字滑窗）。"""
    tokens: set[str] = set()
    for chunk in SPLIT_PATTERN.split((text or "").lower()):
        if not chunk:
            continue
        if CJK_PATTERN.search(chunk):
            if len(chunk) == 1:
                tokens.add(chunk)
            else:
                tokens.update(chunk[index : index + 2] for index in range(len(chunk) - 1))
        else:
            tokens.add(chunk)
    return {token for token in tokens if token and token not in STOPWORDS}


def overlap_ratio(left: set[str], right: set[str]) -> float:
    """关键词命中率：交集大小 / 较短集合大小（任一方为空记 0）。"""
    if not left or not right:
        return 0.0
    return len(left & right) / min(len(left), len(right))


def _time_score(diff_seconds: float) -> tuple[int, str | None]:
    """事件时间差 → (分数, 可读原因)。"""
    if diff_seconds <= SECONDS_PER_DAY:
        hours = max(1, round(diff_seconds / SECONDS_PER_HOUR))
        return MAX_TIME_SCORE, f"时间接近：相差约 {hours} 小时"
    if diff_seconds <= 3 * SECONDS_PER_DAY:
        return 8, "时间接近：相差不超过 3 天"
    if diff_seconds <= 7 * SECONDS_PER_DAY:
        return 5, "时间接近：相差不超过 7 天"
    if diff_seconds <= 30 * SECONDS_PER_DAY:
        return 2, "时间接近：相差不超过 30 天"
    return 0, None


def score_pair(source: Item, target: Item) -> tuple[int, list[str]]:
    """给两条物品打分（0~100），同时生成"为什么匹配"的可读原因列表。"""
    total = 0.0
    reasons: list[str] = []

    # 1) 分类（30）
    if source.category_id == target.category_id:
        total += WEIGHT_CATEGORY
        category_name = target.category.name if target.category is not None else ""
        reasons.append(f"分类相同：{category_name}" if category_name else "分类相同")

    # 2) 标题（25）
    source_title = tokenize(source.title)
    target_title = tokenize(target.title)
    title_ratio = overlap_ratio(source_title, target_title)
    if title_ratio > 0:
        total += WEIGHT_TITLE * title_ratio
        common = sorted(source_title & target_title)[:5]
        reasons.append("标题共同关键词：" + "、".join(common))

    # 3) 描述（20）
    description_ratio = overlap_ratio(
        tokenize(source.description), tokenize(target.description)
    )
    if description_ratio > 0:
        total += WEIGHT_DESCRIPTION * description_ratio
        if description_ratio >= 0.3:
            reasons.append("描述内容相近")

    # 4) 地点（15）
    if source.location.strip() and source.location.strip() == target.location.strip():
        total += WEIGHT_LOCATION
        reasons.append(f"地点相同：{target.location}")
    else:
        location_ratio = overlap_ratio(
            tokenize(source.location), tokenize(target.location)
        )
        if location_ratio > 0:
            total += WEIGHT_LOCATION * location_ratio
            reasons.append(f"地点相近：{source.location} ↔ {target.location}")

    # 5) 时间（10）
    diff_seconds = abs((source.event_time - target.event_time).total_seconds())
    time_points, time_reason = _time_score(diff_seconds)
    if time_points:
        total += time_points
        if time_reason:
            reasons.append(time_reason)

    return min(100, int(round(total))), reasons


# --------------------------------------------------------------------------- 查询
def find_matches(db: Session, item: Item, *, limit: int = MAX_CANDIDATES) -> list[MatchResult]:
    """找出与该物品最相似的候选（只读：不写数据库、不改状态）。"""
    opposite_type = ITEM_TYPE_FOUND if item.item_type == ITEM_TYPE_LOST else ITEM_TYPE_LOST
    candidates = db.scalars(
        select(Item)
        .options(
            selectinload(Item.category),
            selectinload(Item.publisher),
            selectinload(Item.images),
        )
        .where(
            Item.id != item.id,
            Item.item_type == opposite_type,
            Item.status.in_((ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING)),
        )
        .order_by(Item.created_at.desc(), Item.id.desc())
        .limit(MAX_SCAN_ROWS)
    ).all()

    results: list[MatchResult] = []
    for candidate in candidates:
        score, reasons = score_pair(item, candidate)
        if score > 0:
            results.append(MatchResult(item=candidate, score=score, reasons=reasons))

    results.sort(key=lambda result: (-result.score, -result.item.id))
    return results[:limit]


def build_match_hint(db: Session, item: Item) -> MatchHint | None:
    """详情页派生字段 ``match_hint``（只有 ``PUBLISHED``/``PROCESSING`` 才需要计算）。"""
    if item.status not in (ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING):
        return None

    matches = find_matches(db, item)
    if not matches:
        return MatchHint(has_match=False, candidate_count=0, top_score=None)

    threshold = settings.MATCH_SCORE_THRESHOLD
    qualified = [match for match in matches if match.score >= threshold]
    return MatchHint(
        has_match=bool(qualified),
        candidate_count=len(qualified),
        top_score=matches[0].score,
    )


def user_match_feed(
    db: Session, user_id: int, *, limit: int = 5
) -> list[tuple[Item, MatchResult]]:
    """首页"可能匹配"：基于**我发布的**公开信息计算，取分数最高的若干条（只读）。"""
    sources = db.scalars(
        select(Item)
        .where(
            Item.user_id == user_id,
            Item.status.in_((ITEM_STATUS_PUBLISHED, ITEM_STATUS_PROCESSING)),
        )
        .order_by(Item.created_at.desc(), Item.id.desc())
    ).all()

    pairs: list[tuple[Item, MatchResult]] = []
    for source in sources:
        pairs.extend((source, match) for match in find_matches(db, source, limit=3))

    pairs.sort(key=lambda pair: (-pair[1].score, -pair[1].item.id))
    return pairs[:limit]


__all__ = [
    "DISCLAIMER",
    "MAX_CANDIDATES",
    "MatchResult",
    "build_match_hint",
    "find_matches",
    "overlap_ratio",
    "score_pair",
    "tokenize",
    "user_match_feed",
]
