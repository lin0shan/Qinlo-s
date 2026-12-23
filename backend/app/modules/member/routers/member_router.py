"""会员管理 API"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.modules.member.schemas import MemberCreate, MemberUpdate, PointsAdjustRequest
from app.modules.member.services import member_service

router = APIRouter(prefix="/api/v1/member", tags=["会员系统"])


@router.get("/members")
def list_members(
    keyword: str = Query(None, description="搜索关键词（姓名/手机号/标签）"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """会员分页列表"""
    items, total = member_service.list_members(db, keyword, page, page_size)
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/members/ranking")
def consumption_ranking(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """消费排行"""
    ranking = member_service.get_consumption_ranking(db, limit)
    return {"items": ranking}


@router.get("/members/{member_id}")
def get_member(member_id: int, db: Session = Depends(get_db)):
    """会员详情（含积分日志）"""
    detail = member_service.get_member_detail(db, member_id)
    if not detail:
        raise HTTPException(404, detail="会员不存在")
    return detail


@router.post("/members", status_code=201)
def create_member(data: MemberCreate, db: Session = Depends(get_db)):
    """创建会员"""
    existing = member_service.get_member_by_phone(db, data.phone)
    if existing:
        raise HTTPException(409, detail="该手机号已注册")
    member = member_service.create_member(db, data)
    return {"id": member.id, "message": "会员创建成功"}


@router.put("/members/{member_id}")
def update_member(member_id: int, data: MemberUpdate, db: Session = Depends(get_db)):
    """更新会员"""
    member = member_service.update_member(db, member_id, data)
    if not member:
        raise HTTPException(404, detail="会员不存在")
    return {"message": "更新成功"}


@router.delete("/members/{member_id}")
def delete_member(member_id: int, db: Session = Depends(get_db)):
    """删除会员"""
    success = member_service.delete_member(db, member_id)
    if not success:
        raise HTTPException(404, detail="会员不存在")
    return {"message": "删除成功"}


@router.post("/members/{member_id}/points")
def adjust_points(member_id: int, data: PointsAdjustRequest, db: Session = Depends(get_db)):
    """积分调整"""
    try:
        result = member_service.adjust_points(db, member_id, data)
        return result
    except ValueError as e:
        raise HTTPException(404, detail=str(e))
