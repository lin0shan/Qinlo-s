"""合同模块 Pydantic schemas"""
from datetime import datetime

from pydantic import BaseModel, Field


class ContractCreate(BaseModel):
    """创建合同"""
    code: str = Field(..., max_length=50, description="合同编号")
    party_a: str = Field(..., max_length=200, description="甲方")
    party_b: str = Field(..., max_length=200, description="乙方")
    amount: float = Field(default=0, ge=0, description="合同金额")
    start_date: datetime = Field(..., description="开始日期")
    end_date: datetime = Field(..., description="结束日期")
    work_order_id: int | None = Field(None, description="关联工单ID")
    remark: str = Field(default="")


class ContractUpdate(BaseModel):
    """更新合同（所有字段可选）"""
    code: str | None = Field(None, max_length=50)
    party_a: str | None = Field(None, max_length=200)
    party_b: str | None = Field(None, max_length=200)
    amount: float | None = Field(None, ge=0)
    start_date: datetime | None = None
    end_date: datetime | None = None
    work_order_id: int | None = None
    status: str | None = Field(None, max_length=20)
    remark: str | None = None


class ContractResponse(BaseModel):
    """合同响应"""
    id: int
    code: str
    party_a: str
    party_b: str
    amount: float
    start_date: datetime
    end_date: datetime
    work_order_id: int | None = None
    work_order_code: str = ""
    status: str
    file_path: str
    remark: str
    days_until_expiry: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}
