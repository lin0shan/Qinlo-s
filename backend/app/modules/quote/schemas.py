"""报价模块 Pydantic schemas"""


from pydantic import BaseModel, Field


class QuoteItem(BaseModel):
    """报价明细项"""
    name: str = Field(..., max_length=200)
    spec: str = Field(default="", max_length=100)
    qty: int = Field(..., ge=1)
    unit_price: float = Field(..., ge=0)
    amount: float = Field(..., ge=0)


class QuoteCreate(BaseModel):
    customer: str = Field(default="", max_length=100)
    requirement: str = Field(default="")
    items: list[QuoteItem] = Field(default_factory=list)
    total_amount: float = Field(default=0, ge=0)
    bom_template_id: int | None = None


class QuoteUpdate(BaseModel):
    customer: str | None = Field(None, max_length=100)
    requirement: str | None = None
    items: list[QuoteItem] | None = None
    total_amount: float | None = Field(None, ge=0)


class QuoteStatusUpdate(BaseModel):
    status: str = Field(..., max_length=20, description="目标状态")


class BomItem(BaseModel):
    """BOM 材料项"""
    material_id: int | None = None
    name: str = Field(..., max_length=200)
    qty: int = Field(..., ge=1)
    spec: str = Field(default="", max_length=100)


class BomTemplateCreate(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=200)
    items: list[BomItem] = Field(default_factory=list)
    industry: str = Field(default="", max_length=50)


class BomTemplateUpdate(BaseModel):
    name: str | None = Field(None, max_length=200)
    items: list[BomItem] | None = None
    industry: str | None = Field(None, max_length=50)
