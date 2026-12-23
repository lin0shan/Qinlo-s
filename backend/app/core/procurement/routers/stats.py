"""采购协同统计 API。"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.procurement.services import stats_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/procurement", tags=["采购协同-统计"])


@router.get("/stats/procurement")
def procurement_stats(db: Session = Depends(get_db)):
    """采购转化率、及时率与工作量统计"""
    return stats_service.get_stats(db)
