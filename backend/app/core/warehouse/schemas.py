"""仓储与预警模块 Pydantic schemas。"""
from pydantic import BaseModel, Field


class WarehouseCreate(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    address: str = Field(default="", max_length=200)


class WarehouseUpdate(BaseModel):
    name: str | None = Field(None, max_length=100)
    address: str | None = Field(None, max_length=200)


class LocationCreate(BaseModel):
    warehouse_id: int
    code: str = Field(..., max_length=50)
    capacity: int = Field(default=0, ge=0)


class LocationUpdate(BaseModel):
    code: str | None = Field(None, max_length=50)
    capacity: int | None = Field(None, ge=0)


class BarcodeRuleCreate(BaseModel):
    code: str = Field(..., max_length=50)
    prefix: str = Field(default="", max_length=20)
    length: int = Field(default=8, ge=4, le=50)
    check_digit: int = Field(default=0, ge=0, le=1)


class BarcodeRuleUpdate(BaseModel):
    prefix: str | None = None
    length: int | None = Field(None, ge=4, le=50)
    check_digit: int | None = Field(None, ge=0, le=1)
    enabled: int | None = Field(None, ge=0, le=1)


class GRNCreate(BaseModel):
    purchase_order_id: int
    warehouse_id: int | None = None
    remark: str = Field(default="")


class ScanIn(BaseModel):
    payload: str = Field(..., max_length=300, description="扫码内容")
    qty: int = Field(default=1, gt=0)
    location_code: str | None = None
    client_op_id: str = Field(..., max_length=100, description="客户端操作 ID，离线重放去重")


class ManualInboundIn(BaseModel):
    material_id: int
    qty: int = Field(..., gt=0)
    lot_no: str = Field(default="", max_length=100)
    location_code: str | None = None
    client_op_id: str = Field(..., max_length=100)
    remark: str = Field(default="")


class ExceptionHandleIn(BaseModel):
    status: str = Field(..., description="已处理/已忽略")
    note: str = Field(default="")


class StockCountCreate(BaseModel):
    warehouse_id: int | None = None
    remark: str = Field(default="")


class StockCountRecordIn(BaseModel):
    material_id: int
    actual_qty: int = Field(..., ge=0)
    location_code: str | None = None
    remark: str = Field(default="")


class TransferIn(BaseModel):
    material_id: int
    from_location_code: str
    to_location_code: str
    qty: int = Field(..., gt=0)


class AlertRuleCreate(BaseModel):
    code: str = Field(..., max_length=50)
    rule_type: str = Field(..., description="安全库存/缺料/呆滞")
    threshold: float = Field(default=0, ge=0)
    days: int = Field(default=0, ge=0)


class AlertRuleUpdate(BaseModel):
    threshold: float | None = Field(None, ge=0)
    days: int | None = Field(None, ge=0)
    enabled: int | None = Field(None, ge=0, le=1)


class AlertHandleIn(BaseModel):
    status: str = Field(..., description="已处理/已忽略")


class AlertPushIn(BaseModel):
    channel: str = Field(default="站内", max_length=20)
    receiver: str = Field(default="", max_length=100)
