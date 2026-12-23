"""采购协同模块 Pydantic schemas。"""
from datetime import datetime

from pydantic import BaseModel, Field


class PurchaseRequestItemIn(BaseModel):
    material_id: int
    spec: str = Field(default="", max_length=100, description="请购规格（空表示沿用物料主数据规格）")
    qty: int = Field(..., gt=0, description="请购数量")
    unit_price: float = Field(default=0, ge=0, description="参考单价")
    needed_date: datetime | None = None
    remark: str = Field(default="")


class PurchaseRequestCreate(BaseModel):
    title: str = Field(..., max_length=200, description="请购标题")
    items: list[PurchaseRequestItemIn] = Field(..., min_length=1)
    needed_date: datetime | None = None
    remark: str = Field(default="")


class PurchasePlanCreate(BaseModel):
    request_ids: list[int] = Field(..., min_length=1, description="来源请购单 ID")
    supplier_id: int | None = None
    promised_date: datetime | None = None
    remark: str = Field(default="")


class OrderStatusIn(BaseModel):
    status: str = Field(..., max_length=20, description="目标协同状态")
    reason: str = Field(default="", description="状态变更原因")


class ChangeRequestIn(BaseModel):
    request_type: str = Field(..., description="数量/交期")
    material_id: int | None = None
    requested_qty: int | None = Field(None, gt=0)
    requested_date: datetime | None = None
    reason: str = Field(default="")


class ChangeRequestActionIn(BaseModel):
    approved: bool
    comment: str = Field(default="")


class DeliveryIn(BaseModel):
    qty: int = Field(..., gt=0, description="本次到货数量")
    delivery_no: str = Field(default="", max_length=50)
    delivered_at: datetime | None = None
    remark: str = Field(default="")


class ReminderIn(BaseModel):
    method: str = Field(default="电话", max_length=50)
    contact: str = Field(default="", max_length=100)
    content: str = Field(default="")
    due_date: datetime | None = None
