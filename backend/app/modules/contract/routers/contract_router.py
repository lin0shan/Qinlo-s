"""合同管理 API"""
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.contract.schemas import ContractCreate, ContractUpdate
from app.modules.contract.services import contract_service

router = APIRouter(prefix="/api/v1/contract", tags=["合同管理"])


@router.get("/contracts")
def list_contracts(
    status: str = Query(None, description="状态筛选：草稿/生效中/已完成/已终止"),
    keyword: str = Query(None, description="搜索关键词（编号/甲方/乙方）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """合同分页列表"""
    items, total = contract_service.list_contracts(db, status, keyword, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/contracts/{contract_id}")
def get_contract(contract_id: int, db: Session = Depends(get_db)):
    """合同详情"""
    result = contract_service.get_contract(db, contract_id)
    if not result:
        raise HTTPException(404, detail="合同不存在")
    return result


@router.post("/contracts", status_code=201)
def create_contract(data: ContractCreate, db: Session = Depends(get_db)):
    """创建合同"""
    contract = contract_service.create_contract(db, data)
    return {"id": contract.id, "message": "合同创建成功"}


@router.put("/contracts/{contract_id}")
def update_contract(contract_id: int, data: ContractUpdate, db: Session = Depends(get_db)):
    """更新合同"""
    contract = contract_service.update_contract(db, contract_id, data)
    if not contract:
        raise HTTPException(404, detail="合同不存在")
    return {"message": "更新成功"}


@router.delete("/contracts/{contract_id}")
def delete_contract(contract_id: int, db: Session = Depends(get_db)):
    """删除合同"""
    success = contract_service.delete_contract(db, contract_id)
    if not success:
        raise HTTPException(404, detail="合同不存在")
    return {"message": "删除成功"}


@router.post("/contracts/{contract_id}/upload")
def upload_file(contract_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    """上传合同附件"""
    if not file.filename:
        raise HTTPException(400, detail="未选择文件")
    if file.content_type and not file.content_type.startswith("application/"):
        raise HTTPException(400, detail="仅支持文档类文件（pdf/word/excel等）")

    file_data = file.file.read()
    result = contract_service.upload_contract_file(db, contract_id, file_data, file.filename)
    if not result:
        raise HTTPException(404, detail="合同不存在")
    return result


@router.get("/work-orders")
def list_work_orders(db: Session = Depends(get_db)):
    """获取可关联的工单列表"""
    orders = contract_service.get_linkable_work_orders(db)
    return {"items": orders}
