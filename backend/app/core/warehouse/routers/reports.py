"""仓储报表与证据导出 API。"""
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.warehouse.services import report_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-报表"])


def _parse_datetime(value: str | None) -> datetime | None:
    """解析 ISO 时间参数"""
    if not value:
        return None
    return datetime.fromisoformat(value)


@router.get("/reports/inbound-detail")
def inbound_detail(
    start: str | None = None,
    end: str | None = None,
    supplier_id: int | None = None,
    db: Session = Depends(get_db),
):
    """入库明细表"""
    return {
        "items": report_service.inbound_detail(db, _parse_datetime(start), _parse_datetime(end), supplier_id)
    }


@router.get("/reports/turnover")
def turnover(db: Session = Depends(get_db)):
    """库存周转分析"""
    return report_service.turnover(db)


@router.get("/reports/audit")
def audit(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """仓储操作审计追踪"""
    items, total = report_service.audit_trail(db, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/reports/evidence")
def export_evidence(
    start: str | None = None,
    end: str | None = None,
    db: Session = Depends(get_db),
):
    """导出评测证据 CSV"""
    content = report_service.export_evidence(db, _parse_datetime(start), _parse_datetime(end))
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=warehouse_evidence.csv"},
    )
