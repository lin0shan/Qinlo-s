"""BOM 模板管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.quote.schemas import BomTemplateCreate, BomTemplateUpdate
from app.modules.quote.services import bom_service, template_service

router = APIRouter(prefix="/api/v1/quote", tags=["报价分析-BOM"])


@router.get("/templates")
def list_templates(
    industry: str = Query(None, description="行业筛选"),
    db: Session = Depends(get_db),
):
    """报价模板列表（从磁盘 JSON 文件读取）"""
    items = template_service.list_template_files(industry)
    return {"items": items}


@router.get("/templates/{industry}/{filename}")
def get_template(industry: str, filename: str):
    """读取指定模板文件"""
    content = template_service.get_template(filename, industry)
    if not content:
        raise HTTPException(404, detail="模板文件不存在")
    return content


@router.get("/bom-templates")
def list_bom_templates(
    industry: str = Query(None, description="行业筛选"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """BOM模板列表"""
    items, total = bom_service.list_bom_templates(db, industry, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.post("/bom-templates", status_code=201)
def create_bom_template(data: BomTemplateCreate, db: Session = Depends(get_db)):
    """创建BOM模板"""
    template = bom_service.create_bom_template(db, data)
    return {"id": template.id, "message": "BOM模板创建成功"}


@router.put("/bom-templates/{template_id}")
def update_bom_template(template_id: int, data: BomTemplateUpdate, db: Session = Depends(get_db)):
    """更新BOM模板"""
    template = bom_service.update_bom_template(db, template_id, data)
    if not template:
        raise HTTPException(404, detail="BOM模板不存在")
    return {"message": "更新成功"}


@router.delete("/bom-templates/{template_id}")
def delete_bom_template(template_id: int, db: Session = Depends(get_db)):
    """删除BOM模板"""
    success = bom_service.delete_bom_template(db, template_id)
    if not success:
        raise HTTPException(404, detail="BOM模板不存在")
    return {"message": "删除成功"}
