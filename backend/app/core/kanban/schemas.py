"""任务看板模块 Pydantic schemas"""

from datetime import datetime

from pydantic import BaseModel, Field

# ===== 工单 =====

class WorkOrderCreate(BaseModel):
    title: str = Field(..., max_length=200, description="标题")
    customer: str = Field(default="", max_length=100)
    customer_phone: str = Field(default="", max_length=30)
    attachment_urls: str = Field(default="", description="附件URL（JSON数组字符串）")
    requirement: str = Field(default="")
    quote: float = Field(default=0, ge=0)
    deadline: datetime | None = None


class WorkOrderUpdate(BaseModel):
    title: str | None = Field(None, max_length=200)
    customer: str | None = Field(None, max_length=100)
    customer_phone: str | None = Field(None, max_length=30)
    attachment_urls: str | None = None
    requirement: str | None = None
    quote: float | None = Field(None, ge=0)
    deadline: datetime | None = None
    status: str | None = Field(None, max_length=20)


# ===== 步骤 =====

class TaskStepCreate(BaseModel):
    seq: int = Field(..., ge=1, description="步骤顺序")
    type: str = Field(default="", max_length=50, description="工序类型")
    name: str = Field(..., max_length=200, description="步骤名称")
    assignee: str = Field(default="", max_length=100)


class TaskStepUpdate(BaseModel):
    seq: int | None = Field(None, ge=1)
    type: str | None = Field(None, max_length=50)
    name: str | None = Field(None, max_length=200)
    assignee: str | None = Field(None, max_length=100)
