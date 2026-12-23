"""Excel 导出服务

单工单对账导出 / 批量导出，含客户/报价/成本/利润/照片列表。
使用 openpyxl 生成 Excel。
"""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.orm import Session

from app.config import settings
from app.core.inventory.services import cost_service
from app.core.kanban.models.task_photo import TaskPhoto
from app.core.kanban.models.task_step import TaskStep
from app.core.kanban.models.work_order import WorkOrder
from app.logging import get_logger

logger = get_logger("operations")

# 表头样式
HEADER_FONT = Font(bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="1989fa", end_color="1989fa", fill_type="solid")
CENTER_ALIGN = Alignment(horizontal="center", vertical="center")


def _create_workbook() -> Workbook:
    """创建带样式的工作簿"""
    wb = Workbook()
    return wb


def _style_header(ws, columns: list[str]):
    """设置表头样式"""
    for col_idx, col_name in enumerate(columns, 1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = CENTER_ALIGN


def export_single(db: Session, work_order_id: int) -> bytes:
    """单工单对账导出

    含工单信息、步骤明细、成本汇总、完工照片列表
    """
    order = db.query(WorkOrder).filter(WorkOrder.id == work_order_id).first()
    if not order:
        raise ValueError("工单不存在")

    steps = (
        db.query(TaskStep)
        .filter(TaskStep.work_order_id == work_order_id)
        .order_by(TaskStep.seq)
        .all()
    )

    # 成本汇总
    cost = cost_service.get_cost_summary(db, "work_order", work_order_id)
    # 工时成本
    labor_cost = sum((s.labor_minutes or 0) / 60 * settings.HOURLY_RATE for s in steps)
    total_cost = cost["material_cost"] + labor_cost
    profit = (order.quote or 0) - total_cost

    wb = _create_workbook()

    # Sheet1: 工单信息
    ws1 = wb.active
    ws1.title = "工单对账"
    info_rows = [
        ("工单编号", order.code),
        ("标题", order.title),
        ("客户", order.customer),
        ("客户电话", order.customer_phone),
        ("报价", order.quote or 0),
        ("状态", order.status),
        ("交付日期", order.deadline.isoformat() if order.deadline else ""),
        ("创建时间", order.created_at.isoformat() if order.created_at else ""),
        ("", ""),
        ("材料成本", cost["material_cost"]),
        ("工时成本", round(labor_cost, 2)),
        ("总成本", round(total_cost, 2)),
        ("利润", round(profit, 2)),
    ]
    for row_idx, (label, value) in enumerate(info_rows, 1):
        ws1.cell(row=row_idx, column=1, value=label).font = Font(bold=True)
        ws1.cell(row=row_idx, column=2, value=value)

    # Sheet2: 步骤明细
    ws2 = wb.create_sheet("步骤明细")
    step_cols = ["序号", "工序类型", "步骤名称", "状态", "负责人", "工时(分钟)", "照片数", "开工时间", "完工时间"]
    _style_header(ws2, step_cols)
    for row_idx, s in enumerate(steps, 2):
        ws2.cell(row=row_idx, column=1, value=s.seq)
        ws2.cell(row=row_idx, column=2, value=s.type)
        ws2.cell(row=row_idx, column=3, value=s.name)
        ws2.cell(row=row_idx, column=4, value=s.status)
        ws2.cell(row=row_idx, column=5, value=s.assignee)
        ws2.cell(row=row_idx, column=6, value=s.labor_minutes or 0)
        ws2.cell(row=row_idx, column=7, value=s.photo_count or 0)
        ws2.cell(row=row_idx, column=8, value=s.start_time.isoformat() if s.start_time else "")
        ws2.cell(row=row_idx, column=9, value=s.end_time.isoformat() if s.end_time else "")

    # Sheet3: 完工照片
    ws3 = wb.create_sheet("完工照片")
    photo_cols = ["步骤序号", "步骤名称", "照片路径", "备注", "上传时间"]
    _style_header(ws3, photo_cols)
    photo_row = 2
    for s in steps:
        photos = (
            db.query(TaskPhoto)
            .filter(TaskPhoto.task_step_id == s.id)
            .order_by(TaskPhoto.uploaded_at)
            .all()
        )
        for p in photos:
            ws3.cell(row=photo_row, column=1, value=s.seq)
            ws3.cell(row=photo_row, column=2, value=s.name)
            ws3.cell(row=photo_row, column=3, value=p.file_path)
            ws3.cell(row=photo_row, column=4, value=p.remark)
            ws3.cell(row=photo_row, column=5, value=p.uploaded_at.isoformat() if p.uploaded_at else "")
            photo_row += 1

    # 输出为字节
    buffer = io.BytesIO()
    wb.save(buffer)
    logger.info("export_single", work_order_id=work_order_id, code=order.code)
    return buffer.getvalue()


def export_batch(db: Session) -> bytes:
    """批量导出所有工单汇总"""
    orders = db.query(WorkOrder).order_by(WorkOrder.created_at.desc()).all()

    wb = _create_workbook()
    ws = wb.active
    ws.title = "工单汇总"
    cols = ["工单编号", "标题", "客户", "报价", "状态", "步骤数", "材料成本", "工时成本", "总成本", "利润", "创建时间"]
    _style_header(ws, cols)

    for row_idx, o in enumerate(orders, 2):
        steps = (
            db.query(TaskStep)
            .filter(TaskStep.work_order_id == o.id)
            .order_by(TaskStep.seq)
            .all()
        )
        cost = cost_service.get_cost_summary(db, "work_order", o.id)
        labor_cost = sum((s.labor_minutes or 0) / 60 * settings.HOURLY_RATE for s in steps)
        total_cost = cost["material_cost"] + labor_cost
        profit = (o.quote or 0) - total_cost

        ws.cell(row=row_idx, column=1, value=o.code)
        ws.cell(row=row_idx, column=2, value=o.title)
        ws.cell(row=row_idx, column=3, value=o.customer)
        ws.cell(row=row_idx, column=4, value=o.quote or 0)
        ws.cell(row=row_idx, column=5, value=o.status)
        ws.cell(row=row_idx, column=6, value=len(steps))
        ws.cell(row=row_idx, column=7, value=cost["material_cost"])
        ws.cell(row=row_idx, column=8, value=round(labor_cost, 2))
        ws.cell(row=row_idx, column=9, value=round(total_cost, 2))
        ws.cell(row=row_idx, column=10, value=round(profit, 2))
        ws.cell(row=row_idx, column=11, value=o.created_at.isoformat() if o.created_at else "")

    buffer = io.BytesIO()
    wb.save(buffer)
    logger.info("export_batch", count=len(orders))
    return buffer.getvalue()
