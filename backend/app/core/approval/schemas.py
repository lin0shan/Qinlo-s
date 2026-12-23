"""审批模块 Pydantic schemas"""
from datetime import datetime

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    parent_id: int | None = None
    level: int = Field(default=0, ge=0)
    manager_user_id: int | None = None
    sort_order: int = Field(default=0)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(None, max_length=100)
    parent_id: int | None = None
    level: int | None = Field(None, ge=0)
    manager_user_id: int | None = None
    sort_order: int | None = None
    status: str | None = Field(None, max_length=10)


class OrganizationOut(BaseModel):
    id: int
    code: str
    name: str
    parent_id: int | None = None
    level: int
    manager_user_id: int | None = None
    sort_order: int
    status: str

    model_config = {"from_attributes": True}


class RuleCreate(BaseModel):
    doc_type: str = Field(..., max_length=50)
    step_no: int = Field(..., ge=1)
    approver_source: str = Field(..., max_length=20, description="部门负责人/总经理")


class RuleOut(BaseModel):
    id: int
    doc_type: str
    step_no: int
    approver_source: str
    enabled: int

    model_config = {"from_attributes": True}


class StepOut(BaseModel):
    id: int
    step_no: int
    approver_id: int | None = None
    approver_source: str
    status: str
    comment: str
    acted_at: datetime | None = None

    model_config = {"from_attributes": True}


class InstanceOut(BaseModel):
    id: int
    doc_type: str
    doc_id: int
    status: str
    current_step: int
    applicant_id: int
    org_id: int | None = None
    amount: float
    external_ref: str
    created_at: datetime | None = None
    finished_at: datetime | None = None
    steps: list[StepOut] = []

    model_config = {"from_attributes": True}


class ApprovalActionIn(BaseModel):
    approved: bool = Field(..., description="是否通过")
    comment: str = Field(default="", description="审批意见")
