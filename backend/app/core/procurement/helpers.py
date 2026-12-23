"""采购协同路由公共工具。"""
from fastapi import HTTPException, Request


def get_actor(request: Request) -> dict:
    """从请求上下文读取当前登录用户"""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(401, detail="未登录")
    return user


def actor_label(user: dict) -> str:
    """生成操作人显示文本"""
    return str(user.get("username") or user.get("display_name") or user.get("user_id") or "system")
