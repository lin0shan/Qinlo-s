"""报价分析报表 API

提供成交率、平均报价、报价趋势等分析数据（ECharts 格式）。
"""

from fastapi import APIRouter, Depends
from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.quote.models.quote import Quote

router = APIRouter(prefix="/api/v1/quote", tags=["报价分析-报表"])


@router.get("/report/overview")
def report_overview(db: Session = Depends(get_db)):
    """报价分析概览：成交率、平均报价、状态分布、月度趋势"""
    # 状态分布
    status_rows = (
        db.query(Quote.status, func.count(Quote.id))
        .group_by(Quote.status)
        .all()
    )
    status_dist = {status: 0 for status in ["草稿", "已发送", "已确认", "已拒绝", "已转化"]}
    for status, count in status_rows:
        status_dist[status] = count

    total = sum(status_dist.values())
    confirmed = status_dist.get("已确认", 0) + status_dist.get("已转化", 0)
    win_rate = round(confirmed / total * 100, 1) if total > 0 else 0

    # 平均报价
    avg_amount = (
        db.query(func.avg(Quote.total_amount)).scalar() or 0
    )

    # 月度趋势（最近12个月）
    monthly_rows = (
        db.query(
            extract("year", Quote.created_at).label("year"),
            extract("month", Quote.created_at).label("month"),
            func.count(Quote.id).label("count"),
            func.sum(Quote.total_amount).label("total"),
        )
        .group_by("year", "month")
        .order_by("year", "month")
        .all()
    )

    months = []
    for row in monthly_rows:
        months.append({
            "period": f"{int(row.year)}-{int(row.month):02d}",
            "count": row.count,
            "total_amount": round(row.total or 0, 2),
        })

    return {
        "total": total,
        "confirmed": confirmed,
        "win_rate": win_rate,
        "avg_amount": round(avg_amount, 2),
        "status_distribution": [
            {"name": s, "value": c} for s, c in status_dist.items() if c > 0
        ],
        "monthly_trend": months[-12:],
    }
