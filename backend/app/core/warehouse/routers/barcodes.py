"""条码规则与标签 API。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.warehouse import schemas
from app.core.warehouse.services import barcode_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/warehouse", tags=["仓储-条码"])


@router.get("/barcode-rules")
def list_rules(db: Session = Depends(get_db)):
    """条码规则列表"""
    return {"items": barcode_service.list_rules(db)}


@router.post("/barcode-rules", status_code=201)
def create_rule(data: schemas.BarcodeRuleCreate, db: Session = Depends(get_db)):
    """新建条码规则"""
    try:
        rule = barcode_service.create_rule(db, data)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    return {"id": rule.id, "code": rule.code}


@router.put("/barcode-rules/{rule_id}")
def update_rule(rule_id: int, data: schemas.BarcodeRuleUpdate, db: Session = Depends(get_db)):
    """编辑条码规则"""
    rule = barcode_service.update_rule(db, rule_id, data)
    if not rule:
        raise HTTPException(404, detail="条码规则不存在")
    return {"message": "更新成功"}


@router.get("/barcodes/label/{material_id}")
def build_label(material_id: int, db: Session = Depends(get_db)):
    """生成物料标签，内容只含物料编码"""
    try:
        return barcode_service.build_label(db, material_id)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/barcodes/identify")
def identify(payload: str, db: Session = Depends(get_db)):
    """识别扫码内容类型"""
    return barcode_service.identify(db, payload)
