"""创建管理员账号（**由项目所有者本人在终端运行**，AI 不执行、不接触密码）。

用法（在项目根目录）::

    backend\\.venv\\Scripts\\python.exe backend\\scripts\\init_admin.py            # 交互输入密码（不回显）
    backend\\.venv\\Scripts\\python.exe backend\\scripts\\init_admin.py --generate # 生成随机密码，只在终端显示一次

规则（docs/03 §14、docs/08 §6、docs/09 S-2）：
- 账号信息来自 ``settings.ADMIN_USERNAME`` / ``settings.ADMIN_EMAIL``（backend/.env）；
- 密码**不写入任何文件**，终端输入或一次性显示，数据库只存 bcrypt 哈希；
- 创建出来的账号 ``must_change_password=True``，首次登录被强制改密；
- 用户名已存在时直接跳过（幂等），不会覆盖已有账号或其密码。
"""
from __future__ import annotations

import argparse
import getpass
import secrets
import string
import sys
from pathlib import Path

# 让脚本能 import 到 backend/app（脚本位于 backend/scripts/ 下）
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.constants import ROLE_ADMIN, USER_STATUS_ACTIVE  # noqa: E402
from app.core.security import hash_password, validate_password_strength  # noqa: E402
from app.database.init_db import init_database  # noqa: E402
from app.database.session import SessionLocal  # noqa: E402
from app.models.user import User  # noqa: E402

PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#%^&*"


def _generate_password(length: int = 16) -> str:
    """生成一个同时包含字母与数字的随机密码。"""
    while True:
        candidate = "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))
        if any(c.isalpha() for c in candidate) and any(c.isdigit() for c in candidate):
            return candidate


def _read_password(generate: bool) -> str:
    """读取密码：--generate 自动生成；否则交互输入两次（不回显）。"""
    if generate:
        return _generate_password()
    password = getpass.getpass("请输入管理员初始密码（输入时不显示）：")
    confirm = getpass.getpass("请再次输入以确认：")
    if password != confirm:
        raise SystemExit("两次输入的密码不一致，已取消。")
    try:
        validate_password_strength(password)
    except ValueError as exc:
        raise SystemExit(f"密码不符合规则：{exc}")
    return password


def main() -> int:
    parser = argparse.ArgumentParser(description="创建 LostRadar 管理员账号（幂等）")
    parser.add_argument(
        "--generate",
        action="store_true",
        help="生成随机密码并只在终端显示一次（不交互输入）",
    )
    args = parser.parse_args()

    username = settings.ADMIN_USERNAME.strip()
    email = settings.ADMIN_EMAIL.strip().lower()
    if not username or not email:
        raise SystemExit("ADMIN_USERNAME / ADMIN_EMAIL 未配置，请检查 backend/.env")

    # 确保表结构是最新的（这一步会执行 alembic upgrade head，属于用户本人主动操作）
    init_database()

    password = _read_password(args.generate)

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.username == username))
        if existing is not None:
            print(f"已存在用户 {username!r}（id={existing.id}），本次不创建、不修改密码。")
            return 0

        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            nickname="管理员",
            role=ROLE_ADMIN,
            status=USER_STATUS_ACTIVE,
            must_change_password=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    print(f"管理员账号已创建：{username}（id={user.id}，role=ADMIN）")
    print("首次登录必须修改密码；账号密码不在任何文件中保存。")
    if args.generate:
        print(f"本次生成的初始密码（只显示这一次，请立即保存）：{password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
