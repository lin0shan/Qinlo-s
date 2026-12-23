"""成本核算 API"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.inventory.services import cost_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/inventory", tags=["进销存-成本"])


@router.get("/cost/{ref_type}/{ref_id}")
def get_cost_summary(ref_type: str, ref_id: int, db: Session = Depends(get_db)):
    """按单据归集成本（材料成本 + 工时成本 + 利润）"""
    return cost_service.get_cost_summary(db, ref_type, ref_id)


@router.get("/cost-report")
def get_cost_report(
    months: int = Query(6, ge=1, le=24, description="最近 N 个月"),
    db: Session = Depends(get_db),
):
    """成本趋势报表（按月汇总，ECharts 数据格式）"""
    return cost_service.get_cost_report(db, months)
