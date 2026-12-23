"""工单管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.kanban.schemas import WorkOrderCreate, WorkOrderUpdate
from app.core.kanban.services import export_service, work_order_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/kanban", tags=["任务看板-工单"])


@router.post("/work-orders", status_code=201)
def create_work_order(data: WorkOrderCreate, db: Session = Depends(get_db)):
    """创建工单"""
    order = work_order_service.create_work_order(db, data)
    return {"id": order.id, "code": order.code, "message": "工单创建成功"}


@router.get("/work-orders")
def list_work_orders(
    status: str = Query(None, description="状态筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """工单列表"""
    items, total = work_order_service.list_work_orders(db, status, page, page_size)
    result = []
    for o in items:
        result.append({
            "id": o.id,
            "code": o.code,
            "title": o.title,
            "customer": o.customer,
            "customer_phone": o.customer_phone,
            "quote": o.quote,
            "deadline": o.deadline.isoformat() if o.deadline else None,
            "status": o.status,
            "created_at": o.created_at.isoformat() if o.created_at else None,
            "steps_count": len(o.steps) if o.steps else 0,
        })
    return {"items": result, "total": total, "page": page, "page_size": page_size}


@router.get("/work-orders/{order_id}")
def get_work_order(order_id: int, db: Session = Depends(get_db)):
    """工单详情（含步骤）"""
    o = work_order_service.get_work_order(db, order_id)
    if not o:
        raise HTTPException(404, detail="工单不存在")
    return {
        "id": o.id,
        "code": o.code,
        "title": o.title,
        "customer": o.customer,
        "customer_phone": o.customer_phone,
        "attachment_urls": o.attachment_urls,
        "requirement": o.requirement,
        "quote": o.quote,
        "deadline": o.deadline.isoformat() if o.deadline else None,
        "status": o.status,
        "created_at": o.created_at.isoformat() if o.created_at else None,
        "steps": [
            {
                "id": s.id,
                "seq": s.seq,
                "type": s.type,
                "name": s.name,
                "status": s.status,
                "assignee": s.assignee,
                "start_time": s.start_time.isoformat() if s.start_time else None,
                "end_time": s.end_time.isoformat() if s.end_time else None,
                "labor_minutes": s.labor_minutes,
                "photo_count": s.photo_count,
            }
            for s in o.steps
        ],
    }


@router.put("/work-orders/{order_id}")
def update_work_order(order_id: int, data: WorkOrderUpdate, db: Session = Depends(get_db)):
    """更新工单"""
    order = work_order_service.update_work_order(db, order_id, data)
    if not order:
        raise HTTPException(404, detail="工单不存在")
    return {"message": "更新成功"}


@router.delete("/work-orders/{order_id}")
def delete_work_order(order_id: int, db: Session = Depends(get_db)):
    """删除工单"""
    success = work_order_service.delete_work_order(db, order_id)
    if not success:
        raise HTTPException(404, detail="工单不存在")
    return {"message": "删除成功"}


@router.get("/work-orders/{order_id}/export")
def export_single_work_order(order_id: int, db: Session = Depends(get_db)):
    """单工单对账导出 Excel"""
    try:
        content = export_service.export_single(db, order_id)
    except ValueError as e:
        raise HTTPException(404, detail=str(e))
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=work_order_{order_id}.xlsx"},
    )


@router.get("/work-orders-export")
def export_batch_work_orders(db: Session = Depends(get_db)):
    """批量导出所有工单汇总 Excel"""
    content = export_service.export_batch(db)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=work_orders_batch.xlsx"},
    )
