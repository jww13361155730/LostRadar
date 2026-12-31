"""图片保存/删除（头像与物品图共用，依据 docs/02 §9 图片存储与访问安全）。

安全要点：
1. 扩展名白名单 + **文件头魔数校验**（防止把 .exe 改名成 .jpg）；
2. 文件名由服务端生成（``uuid4``），不使用用户原始文件名（防路径注入、防覆盖）；
3. 大小限制在读取时生效（最多读 ``上限+1`` 字节，不会把大文件整个读进内存）；
4. 删除只接受数据库里存的相对路径，``resolve()`` 后必须仍在上传目录内（防目录穿越）。
"""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.constants import ALLOWED_IMAGE_EXTENSIONS
from app.core.exceptions import BusinessError, FileTooLargeError

logger = logging.getLogger(__name__)

# 扩展名 → 期望的文件头格式
_EXTENSION_FORMATS = {
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".png": "png",
    ".webp": "webp",
}
ALLOWED_EXTENSIONS = tuple(ext for ext in ALLOWED_IMAGE_EXTENSIONS if ext in _EXTENSION_FORMATS)
UPLOADS_URL_PREFIX = "/uploads/"


def _detect_format(head: bytes) -> str | None:
    """根据文件头判断真实图片格式；不是受支持的图片则返回 None。"""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(file: UploadFile, *, subdir: str, max_size_mb: int) -> str:
    """保存一张图片，返回数据库用的相对路径（如 ``/uploads/avatars/2026/12/xxx.jpg``）。"""
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise BusinessError("仅支持 jpg、jpeg、png、webp 格式的图片")

    max_bytes = max_size_mb * 1024 * 1024
    content = file.file.read(max_bytes + 1)  # 多读 1 字节用于判断"超限"
    if not content:
        raise BusinessError("上传的文件为空")
    if len(content) > max_bytes:
        raise FileTooLargeError(f"图片不能超过 {max_size_mb}MB")

    detected = _detect_format(content[:16])
    if detected is None:
        raise BusinessError("文件内容不是有效的图片")
    if detected != _EXTENSION_FORMATS[suffix]:
        raise BusinessError("文件扩展名与真实内容不一致")

    now = datetime.now()
    relative_dir = f"{subdir}/{now:%Y/%m}"
    target_dir = settings.upload_path / relative_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}{suffix}"
    (target_dir / filename).write_bytes(content)
    logger.info("图片已保存 | %s | %d 字节", f"{relative_dir}/{filename}", len(content))
    return f"{UPLOADS_URL_PREFIX}{relative_dir}/{filename}"


def delete_image(relative_url: str | None) -> bool:
    """删除数据库里记录的图片文件（只允许上传目录内部，越界路径直接拒绝）。"""
    if not relative_url or not relative_url.startswith(UPLOADS_URL_PREFIX):
        return False
    upload_root = settings.upload_path.resolve()
    target = (upload_root / relative_url[len(UPLOADS_URL_PREFIX) :]).resolve()
    if upload_root != target.parent and upload_root not in target.parents:
        logger.warning("拒绝删除上传目录之外的文件 | %s", target)
        return False
    try:
        target.unlink(missing_ok=True)
    except OSError as exc:  # 文件被占用等问题不该让业务失败
        logger.warning("删除图片失败 | %s | %s", target, exc)
        return False
    return True
