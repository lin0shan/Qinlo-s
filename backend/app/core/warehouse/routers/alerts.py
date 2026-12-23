"""库存预警 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.warehouse import schemas
from app.core.warehouse.services import alert_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-预警"])


@router.get("/alert-rules")
def list_rules(db: Session = Depends(get_db)):
    """预警规则列表"""
    return {"items": alert_service.list_rules(db)}


@router.post("/alert-rules", status_code=201)
def create_rule(data: schemas.AlertRuleCreate, db: Session = Depends(get_db)):
    """新建预警规则"""
    try:
        rule = alert_service.create_rule(db, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": rule.id, "code": rule.code}


@router.put("/alert-rules/{rule_id}")
def update_rule(rule_id: int, data: schemas.AlertRuleUpdate, db: Session = Depends(get_db)):
    """编辑预警规则"""
    rule = alert_service.update_rule(db, rule_id, data)
    if not rule:
        raise HTTPException(404, detail="预警规则不存在")
    return {"message": "更新成功"}


@router.post("/alerts/generate")
def generate_events(db: Session = Depends(get_db)):
    """按规则生成预警事件"""
    return alert_service.generate_events(db)


@router.get("/alerts")
def list_events(status: str | None = None, rule_type: str | None = None, db: Session = Depends(get_db)):
    """预警事件列表"""
    return {"items": alert_service.list_events(db, status, rule_type)}


@router.post("/alerts/{event_id}/handle")
def handle_event(event_id: int, data: schemas.AlertHandleIn, db: Session = Depends(get_db)):
    """处理预警事件"""
    try:
        return alert_service.handle_event(db, event_id, data.status)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.post("/alerts/{event_id}/push", status_code=201)
def push_event(event_id: int, data: schemas.AlertPushIn, db: Session = Depends(get_db)):
    """推送预警事件"""
    try:
        return alert_service.push_event(db, event_id, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/alert-pushes")
def list_pushes(db: Session = Depends(get_db)):
    """推送记录"""
    return {"items": alert_service.list_pushes(db)}
