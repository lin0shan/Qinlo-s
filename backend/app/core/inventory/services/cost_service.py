"""成本核算服务

按单据维度归集成本：
- 材料成本 = SUM(|log.qty| * batch.cost_price) WHERE log.ref_type AND log.ref_id 匹配且 log.qty < 0（出库）
- 工时成本 = SUM(step.labor_minutes / 60 * hourly_rate)（Phase 3 实现 TaskStep 后补充）
- 利润 = 收入 - 材料成本 - 工时成本
"""


from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.inventory.models.material import InventoryBatch, InventoryLog
from app.logging import get_logger

logger = get_logger("operations")


def get_cost_summary(db: Session, ref_type: str, ref_id: int) -> dict:
    """按单据归集成本

    Args:
        db: 数据库会话
        ref_type: 关联单据类型（如 work_order / purchase_order）
        ref_id: 关联单据 ID

    Returns:
        {material_cost, labor_cost, total_cost, revenue, profit, items: []}
    """
    # 查询该单据的所有出库流水（qty < 0）
    logs = (
        db.query(InventoryLog, InventoryBatch)
        .outerjoin(InventoryBatch, InventoryLog.batch_id == InventoryBatch.id)
        .filter(
            InventoryLog.ref_type == ref_type,
            InventoryLog.ref_id == ref_id,
            InventoryLog.qty < 0,
        )
        .all()
    )

    material_items = []
    material_cost = 0.0
    for log, batch in logs:
        cost_price = batch.cost_price if batch else 0
        line_cost = abs(log.qty) * cost_price
        material_cost += line_cost
        material_items.append({
            "material_id": log.material_id,
            "lot_no": log.lot_no,
            "qty": abs(log.qty),
            "cost_price": cost_price,
            "line_cost": round(line_cost, 2),
        })

    # 工时成本（Phase 3 实现 TaskStep 后补充，当前返回 0）
    labor_cost = 0.0
    labor_items: list[dict] = []

    total_cost = material_cost + labor_cost

    # 收入（工单的报价，Phase 3 实现 WorkOrder 后补充，当前返回 0）
    revenue = 0.0

    profit = revenue - total_cost

    return {
        "ref_type": ref_type,
        "ref_id": ref_id,
        "material_cost": round(material_cost, 2),
        "labor_cost": round(labor_cost, 2),
        "total_cost": round(total_cost, 2),
        "revenue": round(revenue, 2),
        "profit": round(profit, 2),
        "material_items": material_items,
        "labor_items": labor_items,
    }


def get_cost_report(db: Session, months: int = 6) -> dict:
    """成本趋势报表（按月汇总，返回 ECharts 需要的数据格式）

    Args:
        db: 数据库会话
        months: 最近 N 个月

    Returns:
        {months: [], material_costs: [], labor_costs: [], total_costs: [], profits: []}
    """
    # 按月汇总出库材料成本
    rows = (
        db.query(
            func.strftime("%Y-%m", InventoryLog.created_at).label("month"),
            func.sum(func.abs(InventoryLog.qty) * InventoryBatch.cost_price).label("cost"),
        )
        .outerjoin(InventoryBatch, InventoryLog.batch_id == InventoryBatch.id)
        .filter(InventoryLog.qty < 0, InventoryLog.change_type == "领料出库")
        .group_by("month")
        .order_by("month")
        .limit(months)
        .all()
    )

    months_list = [r.month for r in rows]
    material_costs = [round(r.cost or 0, 2) for r in rows]
    labor_costs = [0.0] * len(rows)
    total_costs = [round(m, 2) for m in material_costs]
    profits = [round(-m, 2) for m in material_costs]

    return {
        "months": months_list,
        "material_costs": material_costs,
        "labor_costs": labor_costs,
        "total_costs": total_costs,
        "profits": profits,
    }
