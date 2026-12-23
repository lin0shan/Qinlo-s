"""库存预警规则、事件生成与推送记录服务。"""
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.inventory.models.material import InventoryBatch, InventoryLog, Material
from app.core.procurement.models.purchase_request import PurchaseRequest, PurchaseRequestItem
from app.core.warehouse.models.alert import AlertEvent, AlertPush, AlertRule
from app.core.warehouse.schemas import AlertPushIn, AlertRuleCreate, AlertRuleUpdate
from app.logging import get_logger

logger = get_logger("operations")

ALERT_TYPES = {"安全库存", "缺料", "呆滞"}


def list_rules(db: Session) -> list[dict]:
    """预警规则列表"""
    return [
        {
            "id": rule.id,
            "code": rule.code,
            "rule_type": rule.rule_type,
            "threshold": rule.threshold,
            "days": rule.days,
            "enabled": rule.enabled,
        }
        for rule in db.query(AlertRule).order_by(AlertRule.id).all()
    ]


def create_rule(db: Session, data: AlertRuleCreate) -> AlertRule:
    """新建预警规则"""
    if data.rule_type not in ALERT_TYPES:
        raise ValueError(f"预警类型仅支持 {sorted(ALERT_TYPES)}")
    if db.query(AlertRule).filter(AlertRule.code == data.code).first():
        raise ValueError("预警规则编码已存在")
    rule = AlertRule(**data.model_dump(), enabled=1)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


def update_rule(db: Session, rule_id: int, data: AlertRuleUpdate) -> AlertRule | None:
    """编辑预警规则"""
    rule = db.query(AlertRule).filter(AlertRule.id == rule_id).first()
    if not rule:
        return None
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return rule


def _stock_map(db: Session) -> dict[int, int]:
    """按物料汇总当前库存"""
    result: dict[int, int] = defaultdict(int)
    for batch in db.query(InventoryBatch).filter(InventoryBatch.qty > 0).all():
        result[batch.material_id] += batch.qty
    return result


def _has_pending(db: Session, rule_type: str, material_id: int) -> bool:
    """同类同物料已有待处理事件则不重复生成"""
    return (
        db.query(AlertEvent)
        .filter(
            AlertEvent.rule_type == rule_type,
            AlertEvent.material_id == material_id,
            AlertEvent.status == "待处理",
        )
        .count()
        > 0
    )


def _add_event(db: Session, rule_type: str, material_id: int, level: str, message: str) -> None:
    """新增预警事件（不提交事务）"""
    if _has_pending(db, rule_type, material_id):
        return
    db.add(AlertEvent(
        rule_type=rule_type,
        material_id=material_id,
        level=level,
        message=message,
        status="待处理",
    ))


def generate_events(db: Session) -> dict:
    """按启用规则生成安全库存、缺料、呆滞预警"""
    rules = db.query(AlertRule).filter(AlertRule.enabled == 1).all()
    stock = _stock_map(db)
    created = 0

    for rule in rules:
        if rule.rule_type == "安全库存":
            for material in db.query(Material).filter(Material.safety_stock > 0).all():
                qty = stock.get(material.id, 0)
                threshold = int(rule.threshold) if rule.threshold > 0 else material.safety_stock
                if qty < threshold:
                    _add_event(
                        db,
                        "安全库存",
                        material.id,
                        "紧急" if qty == 0 else "普通",
                        f"{material.code} 当前库存 {qty}，低于安全库存 {threshold}",
                    )
                    created += 1

        elif rule.rule_type == "缺料":
            cutoff = datetime.now() + timedelta(days=rule.days)
            demand: dict[int, int] = defaultdict(int)
            items = (
                db.query(PurchaseRequestItem, PurchaseRequest)
                .join(PurchaseRequest, PurchaseRequestItem.request_id == PurchaseRequest.id)
                .filter(
                    PurchaseRequest.status == "已通过",
                    PurchaseRequest.needed_date.isnot(None),
                    PurchaseRequest.needed_date <= cutoff,
                )
                .all()
            )
            for item, _ in items:
                demand[item.material_id] += item.qty
            for material_id, demand_qty in demand.items():
                gap = demand_qty - stock.get(material_id, 0)
                if gap > 0:
                    material = db.query(Material).filter(Material.id == material_id).first()
                    _add_event(
                        db,
                        "缺料",
                        material_id,
                        "紧急",
                        f"{material.code if material else material_id} 未来 {rule.days} 天缺口 {gap}",
                    )
                    created += 1

        elif rule.rule_type == "呆滞":
            cutoff = datetime.now() - timedelta(days=rule.days)
            for batch in db.query(InventoryBatch).filter(InventoryBatch.qty > 0).all():
                if batch.created_at and batch.created_at > cutoff:
                    continue
                has_outbound = (
                    db.query(InventoryLog)
                    .filter(
                        InventoryLog.batch_id == batch.id,
                        InventoryLog.qty < 0,
                        InventoryLog.created_at >= cutoff,
                    )
                    .count()
                    > 0
                )
                if has_outbound:
                    continue
                material = db.query(Material).filter(Material.id == batch.material_id).first()
                _add_event(
                    db,
                    "呆滞",
                    batch.material_id,
                    "普通",
                    f"{material.code if material else batch.material_id} 批次 {batch.lot_no} 超过 {rule.days} 天无出库",
                )
                created += 1

    db.commit()
    logger.info("alert_events_generated", created=created)
    return {"generated": created, "pending": db.query(AlertEvent).filter(AlertEvent.status == "待处理").count()}


def list_events(db: Session, status: str | None = None, rule_type: str | None = None) -> list[dict]:
    """预警事件列表"""
    q = db.query(AlertEvent)
    if status:
        q = q.filter(AlertEvent.status == status)
    if rule_type:
        q = q.filter(AlertEvent.rule_type == rule_type)
    return [
        {
            "id": event.id,
            "rule_type": event.rule_type,
            "material_id": event.material_id,
            "level": event.level,
            "message": event.message,
            "status": event.status,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
        for event in q.order_by(AlertEvent.created_at.desc()).all()
    ]


def handle_event(db: Session, event_id: int, status: str) -> dict:
    """处理预警事件"""
    if status not in ("已处理", "已忽略"):
        raise ValueError("预警状态仅支持已处理/已忽略")
    event = db.query(AlertEvent).filter(AlertEvent.id == event_id).first()
    if not event:
        raise ValueError("预警事件不存在")
    if event.status != "待处理":
        raise ValueError(f"预警状态为{event.status}，无法处理")
    event.status = status
    event.handled_at = datetime.now()
    db.commit()
    return {"id": event.id, "status": event.status}


def push_event(db: Session, event_id: int, data: AlertPushIn) -> dict:
    """记录预警推送；首期仅站内消息自动成功"""
    event = db.query(AlertEvent).filter(AlertEvent.id == event_id).first()
    if not event:
        raise ValueError("预警事件不存在")
    if data.channel != "站内":
        raise ValueError("首期仅支持站内推送，邮件与企业微信在 V1.1 评估")
    push = AlertPush(
        event_id=event.id,
        channel=data.channel,
        receiver=data.receiver,
        status="已推送",
    )
    db.add(push)
    db.commit()
    db.refresh(push)
    return {"id": push.id, "status": push.status, "channel": push.channel}


def list_pushes(db: Session) -> list[dict]:
    """推送记录列表"""
    return [
        {
            "id": item.id,
            "event_id": item.event_id,
            "channel": item.channel,
            "receiver": item.receiver,
            "status": item.status,
            "error": item.error,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in db.query(AlertPush).order_by(AlertPush.created_at.desc()).all()
    ]
