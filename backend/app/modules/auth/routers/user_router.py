"""用户管理路由

仅管理员可操作用户 CRUD。
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.auth.schemas import UserCreate, UserUpdate
from app.modules.auth.services import auth_service, user_service

router = APIRouter(prefix="/api/v1/auth", tags=["权限管理-用户"])


def _require_admin(request: Request):
    """中间件校验通过后，路由层确认管理员权限"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        raise HTTPException(401, detail="未登录")
    payload = auth_service.verify_token(token)
    if not payload:
        raise HTTPException(401, detail="登录已过期")
    if payload["role"] != "管理员":
        raise HTTPException(403, detail="仅管理员可执行此操作")
    return payload


@router.get("/users")
def list_users(request: Request, db: Session = Depends(get_db)):
    """用户列表（未登录可查看，写操作需管理员）"""
    users = user_service.list_users(db)
    return {"items": users}


@router.post("/users", status_code=201)
def create_user(data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """创建用户"""
    _require_admin(request)
    existing = user_service.get_user_by_username(db, data.username)
    if existing:
        raise HTTPException(409, detail="用户名已存在")
    u = user_service.create_user(db, data)
    return {"id": u.id, "message": "用户创建成功"}


@router.put("/users/{user_id}")
def update_user(user_id: int, data: UserUpdate, request: Request, db: Session = Depends(get_db)):
    """更新用户"""
    _require_admin(request)
    u = user_service.update_user(db, user_id, data)
    if not u:
        raise HTTPException(404, detail="用户不存在")
    return {"message": "更新成功"}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db)):
    """删除用户"""
    _require_admin(request)
    success = user_service.delete_user(db, user_id)
    if not success:
        raise HTTPException(404, detail="用户不存在")
    return {"message": "删除成功"}
