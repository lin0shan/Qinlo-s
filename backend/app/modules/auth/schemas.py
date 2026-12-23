"""权限模块 Pydantic schemas"""
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """登录请求"""
    username: str = Field(..., max_length=50)
    password: str = Field(..., max_length=100)


class TokenResponse(BaseModel):
    """登录响应"""
    access_token: str
    token_type: str = "bearer"
    username: str
    display_name: str
    role: str
    user_id: int
    org_id: int | None = None


class UserInfo(BaseModel):
    """当前用户信息"""
    username: str
    display_name: str
    role: str
    user_id: int
    org_id: int | None = None


class UserCreate(BaseModel):
    """创建用户"""
    username: str = Field(..., max_length=50)
    password: str = Field(..., max_length=100)
    display_name: str = Field(default="", max_length=100)
    role: str = Field(default="查看者", max_length=20)
    org_id: int | None = Field(None, description="所属组织")


class UserUpdate(BaseModel):
    """更新用户"""
    password: str | None = Field(None, max_length=100)
    display_name: str | None = Field(None, max_length=100)
    role: str | None = Field(None, max_length=20)
    org_id: int | None = Field(None, description="所属组织")
    status: str | None = Field(None, max_length=10)
