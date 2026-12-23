"""对账与结算 Pydantic schemas"""
from datetime import datetime

from pydantic import BaseModel, Field


class StatementGenerateIn(BaseModel):
    period: str = Field(..., pattern=r"^\d{4}-\d{2}$", description="对账周期 YYYY-MM")
    supplier_id: int | None = Field(None, description="指定供应商；留空则按全部供应商生成")


class AdjustmentIn(BaseModel):
    source_type: str = Field(..., description="类型：退货/扣款")
    source_id: int | None = Field(None, description="关联单据 ID")
    description: str = Field(default="", max_length=200, description="摘要")
    amount: float = Field(..., description="金额，须为负数")
    remark: str = Field(default="")


class StatementUpdateIn(BaseModel):
    remark: str | None = None


class DiffHandleIn(BaseModel):
    invoice_amount: float = Field(default=0, ge=0, description="发票金额")
    diff_reason: str = Field(default="", description="差异原因（差异 > 0.01 时必填）")


class PaymentCreateIn(BaseModel):
    remark: str = Field(default="")


class PaymentApproveIn(BaseModel):
    approved: bool = Field(..., description="是否批准")
    reject_reason: str = Field(default="", description="驳回原因（驳回时必填）")


class PaymentExecuteIn(BaseModel):
    payment_no: str = Field(..., max_length=100, description="付款流水号")


class StatementItemOut(BaseModel):
    id: int
    source_type: str
    source_id: int | None = None
    description: str
    amount: float
    remark: str

    model_config = {"from_attributes": True}


class StatementOut(BaseModel):
    id: int
    code: str
    supplier_id: int
    supplier_name: str = ""
    period: str
    goods_amount: float
    adjustment_amount: float
    final_amount: float
    invoice_amount: float
    diff: float
    status: str
    confirmed_at: datetime | None = None
    locked_at: datetime | None = None
    remark: str
    items: list[StatementItemOut] = []
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class PaymentOut(BaseModel):
    id: int
    code: str
    statement_id: int
    supplier_id: int
    supplier_name: str = ""
    amount: float
    due_date: datetime | None = None
    status: str
    applicant_id: int | None = None
    approver_id: int | None = None
    applied_at: datetime | None = None
    approved_at: datetime | None = None
    executed_at: datetime | None = None
    payment_no: str = ""
    reject_reason: str = ""
    remark: str
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
