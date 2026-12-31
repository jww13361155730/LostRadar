"""物品图片模型（表 ``item_images``，依据 docs/03-数据库设计.md §6）。

约定：
- 物品删除时图片记录**级联删除**（``ON DELETE CASCADE``），服务层同时删除磁盘文件；
- 不设 ``is_cover`` 字段：``sort_order`` 最小的那张就是封面，少一个可能不一致的字段；
- ``file_path`` 存 ``/uploads/items/2026/12/xxx.jpg`` 这种相对路径，不存绝对路径。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class ItemImage(Base):
    """物品图片（一件物品最多 5 张，由服务层限制）。"""

    __tablename__ = "item_images"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    original_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    file_size: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now
    )

    item: Mapped["Item"] = relationship(back_populates="images")

    def __repr__(self) -> str:  # pragma: no cover - 仅调试用
        return f"<ItemImage id={self.id} item_id={self.item_id} order={self.sort_order}>"
