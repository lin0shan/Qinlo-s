"""请购单 API。"""
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.procurement import schemas
from app.core.procurement.helpers import get_actor
from app.core.procurement.services import import_service, request_service
from app.database import get_db

router = APIRouter(prefix="/api/v1/procurement", tags=["采购协同-请购"])


@router.post("/requests", status_code=201)
def create_request(data: schemas.PurchaseRequestCreate, request: Request, db: Session = Depends(get_db)):
    """创建请购单并启动审批"""
    user = get_actor(request)
    try:
        return request_service.create_request(
            db,
            data,
            applicant_id=int(user["user_id"]),
            org_id=user.get("org_id"),
        )
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/requests")
def list_requests(
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """请购单列表"""
    items, total = request_service.list_requests(db, status, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/requests/import/template")
def download_import_template():
    """下载请购单导入 Excel 模板"""
    return Response(
        content=import_service.build_template(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="purchase_request_template.xlsx"'},
    )


@router.post("/requests/import/preview")
async def preview_import(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """解析 Excel 返回可编辑明细预览（不落库）"""
    content = await file.read()
    try:
        return import_service.parse_import(db, content)
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc


@router.get("/requests/{request_id}")
def get_request(request_id: int, db: Session = Depends(get_db)):
    """请购单详情"""
    detail = request_service.get_request(db, request_id)
    if not detail:
        raise HTTPException(404, detail="请购单不存在")
    return detail


@router.post("/requests/{request_id}/withdraw")
def withdraw_request(request_id: int, request: Request, db: Session = Depends(get_db)):
    """申请人撤回审批中的请购单"""
    user = get_actor(request)
    try:
        return request_service.withdraw_request(db, request_id, int(user["user_id"]))
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
