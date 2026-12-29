"""把演示账号的公开密码换成环境变量里给出的新密码；其余账号停用。在 backend 容器内运行。"""
import os
import sys

sys.path.insert(0, "/app")

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.entities import User  # noqa: E402

with SessionLocal() as db:
    for user in db.query(User).all():
        password = os.environ.get(f"NEW_PASSWORD_{user.username.upper()}")
        if password:
            user.hashed_password = hash_password(password)
        else:
            user.is_active = 0
    db.commit()
print("账号密码已更新")
