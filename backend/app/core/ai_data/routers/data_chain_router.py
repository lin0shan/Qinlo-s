"""AI 数据链只读查询 API

提供结构化 JSON 数据出口，供阶段报告与后续智能规则消费。
MVP 阶段不包含任何智能决策或自动执行。
"""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.ai_data.services import chain_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/data-chain", tags=["数据链"])


@router.get("/consumption/{material_id}")
def consumption_rate(
    material_id: int,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """物料消耗速率（智能提醒下单的数据基础）"""
    return chain_service.get_consumption_rate(db, material_id, days)


@router.get("/in-transit/{material_id}")
def in_transit(material_id: int, db: Session = Depends(get_db)):
    """物料在途量"""
    return {"material_id": material_id, "qty": chain_service.get_in_transit_qty(db, material_id)}


@router.get("/overdue-orders")
def overdue_orders(
    days: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """逾期订单清单（自动催办的数据基础）"""
    return {"items": chain_service.get_overdue_orders(db, days)}


@router.get("/report")
def chain_report(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """阶段性链路完整性报告数据出口"""
    end = datetime.now()
    start = end - timedelta(days=days)
    return chain_service.get_chain_completeness(db, start, end)
