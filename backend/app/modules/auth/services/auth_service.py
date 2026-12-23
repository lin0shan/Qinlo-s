"""认证服务

JWT 签发与验证、bcrypt 密码哈希。
"""
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import settings

TOKEN_EXPIRE_HOURS = 24
ALGORITHM = "HS256"


def _get_secret_key() -> str:
    """JWT 签名密钥：所有环境均从配置显式读取，由 _validate_settings 保证长度。"""
    return settings.JWT_SECRET_KEY


def hash_password(password: str) -> str:
    """bcrypt 哈希密码"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """验证密码"""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_token(username: str, role: str, user_id: int, org_id: int | None = None) -> str:
    """签发 JWT（携带 user_id 与 org_id，供审批人身份与组织路由使用）"""
    payload = {
        "sub": username,
        "role": role,
        "user_id": user_id,
        "org_id": org_id,
        "exp": datetime.now(UTC) + timedelta(hours=TOKEN_EXPIRE_HOURS),
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, _get_secret_key(), algorithm=ALGORITHM)


def verify_token(token: str) -> dict | None:
    """验证 JWT，返回 payload 字典"""
    try:
        payload = jwt.decode(token, _get_secret_key(), algorithms=[ALGORITHM])
        return {
            "username": payload["sub"],
            "role": payload["role"],
            "user_id": payload["user_id"],
            "org_id": payload["org_id"],
        }
    except (jwt.ExpiredSignatureError, jwt.InvalidTokenError):
        return None
