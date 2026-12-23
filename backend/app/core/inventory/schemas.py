"""进销存模块 Pydantic schemas"""

from datetime import datetime

from pydantic import BaseModel, Field

# ===== 材料 =====

class MaterialCreate(BaseModel):
    code: str | None = Field(None, max_length=50, description="物料编码，留空则按 prefix 自动生成")
    prefix: str | None = Field(None, max_length=2, description="大类前缀 RM/ST/AU/SF/FG，code 留空时必填")
    barcode: str = Field(default="", max_length=100, description="物料条码")
    name: str = Field(..., max_length=200, description="名称")
    spec: str = Field(default="", max_length=100, description="规格")
    industry_attr1: str = Field(default="", max_length=100)
    industry_attr2: str = Field(default="", max_length=100)
    category: str = Field(default="", max_length=50)
    unit: str = Field(default="个", max_length=20)
    sale_price: float = Field(default=0, ge=0)
    safety_stock: int = Field(default=0, ge=0)
    remark: str = Field(default="")


class MaterialUpdate(BaseModel):
    name: str | None = Field(None, max_length=200)
    spec: str | None = Field(None, max_length=100)
    industry_attr1: str | None = Field(None, max_length=100)
    industry_attr2: str | None = Field(None, max_length=100)
    category: str | None = Field(None, max_length=50)
    unit: str | None = Field(None, max_length=20)
    sale_price: float | None = Field(None, ge=0)
    safety_stock: int | None = Field(None, ge=0)
    remark: str | None = None


class MaterialResponse(BaseModel):
    id: int
    code: str
    barcode: str = ""
    name: str
    spec: str
    industry_attr1: str
    industry_attr2: str
    category: str
    unit: str
    sale_price: float
    safety_stock: int
    remark: str
    stock_qty: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = {"from_attributes": True}


# ===== 供应商 =====

class SupplierCreate(BaseModel):
    name: str = Field(..., max_length=200)
    contact: str = Field(default="", max_length=100)
    phone: str = Field(default="", max_length=30)
    tax_no: str = Field(default="", max_length=50)
    lead_days: int = Field(default=0, ge=0)
    settlement_method: str = Field(default="月结", max_length=20)
    payment_terms_days: int = Field(default=30, ge=0)
    invoice_title: str = Field(default="", max_length=200)
    invoice_tax_no: str = Field(default="", max_length=50)
    bank_name: str = Field(default="", max_length=100)
    bank_account: str = Field(default="", max_length=100)
    remark: str = Field(default="")


class SupplierUpdate(BaseModel):
    name: str | None = Field(None, max_length=200)
    contact: str | None = Field(None, max_length=100)
    phone: str | None = Field(None, max_length=30)
    tax_no: str | None = Field(None, max_length=50)
    lead_days: int | None = Field(None, ge=0)
    settlement_method: str | None = Field(None, max_length=20)
    payment_terms_days: int | None = Field(None, ge=0)
    invoice_title: str | None = Field(None, max_length=200)
    invoice_tax_no: str | None = Field(None, max_length=50)
    bank_name: str | None = Field(None, max_length=100)
    bank_account: str | None = Field(None, max_length=100)
    remark: str | None = None


class SupplierResponse(BaseModel):
    id: int
    name: str
    contact: str
    phone: str
    tax_no: str
    lead_days: int = 0
    settlement_method: str = "月结"
    payment_terms_days: int = 30
    invoice_title: str = ""
    invoice_tax_no: str = ""
    bank_name: str = ""
    bank_account: str = ""
    remark: str = ""

    model_config = {"from_attributes": True}


# ===== 采购单 =====

class PurchaseItemCreate(BaseModel):
    material_id: int
    lot_no: str = Field(default="", max_length=100, description="批次号")
    qty: int = Field(..., gt=0, description="数量")
    unit_price: float = Field(..., ge=0, description="单价")


class PurchaseOrderCreate(BaseModel):
    supplier_id: int | None = None
    items: list[PurchaseItemCreate] = Field(..., min_length=1)
    remark: str = Field(default="")


class PurchaseItemResponse(BaseModel):
    id: int
    material_id: int
    material_name: str = ""
    lot_no: str = ""
    qty: int
    unit_price: float
    amount: float

    model_config = {"from_attributes": True}


class PurchaseOrderResponse(BaseModel):
    id: int
    code: str
    supplier_id: int | None = None
    supplier_name: str = ""
    total_amount: float
    status: str
    remark: str
    items: list[PurchaseItemResponse] = []
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ===== 库存流水 =====

class InventoryLogResponse(BaseModel):
    id: int
    material_id: int
    material_name: str = ""
    batch_id: int | None = None
    lot_no: str = ""
    change_type: str
    qty: int
    ref_type: str
    ref_id: int
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


# ===== 发票 =====

class InvoiceCreate(BaseModel):
    invoice_no: str = Field(..., max_length=100, description="发票号")
    supplier_id: int | None = None
    invoice_date: datetime = Field(..., description="开票日期")
    tax_amount: float = Field(default=0, ge=0, description="税额")
    total_with_tax: float = Field(..., ge=0, description="价税合计")
    remark: str = Field(default="")
    purchase_order_ids: list[int] = Field(default=[], description="关联采购单 ID 列表")


class InvoiceUpdate(BaseModel):
    invoice_no: str | None = Field(None, max_length=100, description="发票号")
    supplier_id: int | None = None
    invoice_date: datetime | None = None
    tax_amount: float | None = Field(None, ge=0, description="税额")
    total_with_tax: float | None = Field(None, ge=0, description="价税合计")
    remark: str | None = None
    purchase_order_ids: list[int] | None = None


class InvoiceCheck(BaseModel):
    diff_reason: str = Field(default="", description="差异原因（差异 > 阈值时填写）")


class InvoiceResponse(BaseModel):
    id: int
    invoice_no: str
    supplier_id: int | None = None
    supplier_name: str = ""
    invoice_date: datetime
    tax_amount: float
    total_with_tax: float
    status: str
    remark: str
    diff_reason: str = ""
    diff: float = 0.0
    purchase_orders: list[dict] = []
    created_at: datetime | None = None

    model_config = {"from_attributes": True}
