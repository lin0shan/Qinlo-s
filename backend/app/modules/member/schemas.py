"""会员模块 Pydantic schemas"""

from pydantic import BaseModel, Field


class MemberCreate(BaseModel):
    name: str = Field(..., max_length=100)
    phone: str = Field(..., max_length=20)
    gender: str = Field(default="", max_length=10)
    birthday: str = Field(default="", max_length=20)
    tags: str = Field(default="", max_length=200)
    remark: str = Field(default="")


class MemberUpdate(BaseModel):
    name: str | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=20)
    gender: str | None = Field(None, max_length=10)
    birthday: str | None = Field(None, max_length=20)
    tags: str | None = Field(None, max_length=200)
    remark: str | None = None


class PointsAdjustRequest(BaseModel):
    change_type: str = Field(..., max_length=50, description="变更类型")
    points: int = Field(..., description="积分变动（正=增加，负=减少）")
    remark: str = Field(default="")
