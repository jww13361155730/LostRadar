"""模型注册入口。

**所有 ORM 模型都必须在本文件里导入一次**，否则
``Base.metadata.create_all()`` 建表时看不到它们（模型定义本身不会自动生效）。

阶段1 只建立基础结构，尚未创建业务模型；后续阶段按
docs/03-数据库设计.md 依次添加并在这里导入，例如::

    from app.models.user import User  # noqa: F401
"""
from __future__ import annotations

__all__: list[str] = []
