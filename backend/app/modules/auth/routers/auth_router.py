"""认证路由

登录获取 JWT、查询当前用户信息。
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.auth.schemas import LoginRequest, TokenResponse, UserInfo
from app.modules.auth.services import auth_service
from app.modules.auth.services.user_service import get_user_by_username

router = APIRouter(prefix="/api/v1/auth", tags=["权限管理"])


@router.post("/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """用户登录"""
    user = get_user_by_username(db, data.username)
    if not user or not auth_service.verify_password(data.password, user.password_hash):
        raise HTTPException(401, detail="用户名或密码错误")

    if user.status == "禁用":
        raise HTTPException(403, detail="账号已被禁用")

    token = auth_service.create_token(user.username, user.role, user.id, user.org_id)
    return TokenResponse(
        access_token=token,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        user_id=user.id,
        org_id=user.org_id,
    )


@router.get("/me")
def get_me(request: Request):
    """获取当前登录用户信息"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        raise HTTPException(401, detail="未登录")

    payload = auth_service.verify_token(token)
    if not payload:
        raise HTTPException(401, detail="登录已过期")

    return UserInfo(
        username=payload["username"],
        display_name="",
        role=payload["role"],
        user_id=payload["user_id"],
        org_id=payload["org_id"],
    )
