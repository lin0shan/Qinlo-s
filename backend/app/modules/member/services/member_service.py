"""会员管理业务逻辑

提供会员 CRUD、积分管理、消费排行等功能。
积分变更记录写入 MemberPointsLog，会员表 total_spent 和 points 字段实时更新。
"""


from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.modules.member.models.member import Member, MemberPointsLog
from app.modules.member.schemas import MemberCreate, MemberUpdate, PointsAdjustRequest

logger = get_logger("operations")

POINTS_PER_YUAN = 1


def create_member(db: Session, data: MemberCreate) -> Member:
    """创建会员"""
    member = Member(
        name=data.name,
        phone=data.phone,
        gender=data.gender,
        birthday=data.birthday,
        tags=data.tags,
        remark=data.remark,
    )
    db.add(member)
    db.commit()
    db.refresh(member)
    logger.info("member_created", member_id=member.id, name=member.name)
    return member


def get_member(db: Session, member_id: int) -> Member | None:
    """查询会员"""
    return db.query(Member).filter(Member.id == member_id).first()


def get_member_by_phone(db: Session, phone: str) -> Member | None:
    """按手机号查询会员"""
    return db.query(Member).filter(Member.phone == phone).first()


def get_member_detail(db: Session, member_id: int) -> dict | None:
    """会员详情（含积分日志）"""
    m = get_member(db, member_id)
    if not m:
        return None

    logs = (
        db.query(MemberPointsLog)
        .filter(MemberPointsLog.member_id == member_id)
        .order_by(desc(MemberPointsLog.created_at))
        .limit(50)
        .all()
    )

    return {
        "id": m.id,
        "name": m.name,
        "phone": m.phone,
        "gender": m.gender,
        "birthday": m.birthday,
        "tags": m.tags,
        "total_spent": m.total_spent,
        "points": m.points,
        "remark": m.remark,
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
        "points_logs": [
            {
                "id": log.id,
                "change_type": log.change_type,
                "points": log.points,
                "remark": log.remark,
                "created_at": log.created_at.isoformat() if log.created_at else None,
            }
            for log in logs
        ],
    }


def list_members(
    db: Session,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """会员分页列表"""
    q = db.query(Member)
    if keyword:
        q = q.filter(
            Member.name.ilike(f"%{keyword}%")
            | Member.phone.ilike(f"%{keyword}%")
            | Member.tags.ilike(f"%{keyword}%")
        )

    total = q.count()
    items = (
        q.order_by(desc(Member.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    result = []
    for m in items:
        result.append({
            "id": m.id,
            "name": m.name,
            "phone": m.phone,
            "gender": m.gender,
            "tags": m.tags,
            "total_spent": m.total_spent,
            "points": m.points,
            "created_at": m.created_at.isoformat() if m.created_at else None,
        })
    return result, total


def update_member(db: Session, member_id: int, data: MemberUpdate) -> Member | None:
    """更新会员"""
    m = get_member(db, member_id)
    if not m:
        return None

    update_data = data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(m, key, value)

    db.commit()
    db.refresh(m)
    logger.info("member_updated", member_id=member_id)
    return m


def delete_member(db: Session, member_id: int) -> bool:
    """删除会员（级联删除积分日志）"""
    m = get_member(db, member_id)
    if not m:
        return False

    db.delete(m)
    db.commit()
    logger.info("member_deleted", member_id=member_id)
    return True


def adjust_points(db: Session, member_id: int, data: PointsAdjustRequest) -> dict:
    """积分调整（记录日志 + 更新会员积分）

    变更类型: 消费 / 兑换 / 调整
    - 消费: points 为正，自动增加累计消费金额（1元=1分）
    - 兑换: points 为负，扣减积分
    - 调整: 纯积分调整
    """
    m = get_member(db, member_id)
    if not m:
        raise ValueError("会员不存在")

    if data.change_type == "消费":
        m.total_spent += data.points
    m.points += data.points

    log_entry = MemberPointsLog(
        member_id=member_id,
        change_type=data.change_type,
        points=data.points,
        remark=data.remark,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    logger.info(
        "member_points_adjusted",
        member_id=member_id,
        change_type=data.change_type,
        points=data.points,
    )
    return {
        "id": log_entry.id,
        "member_id": member_id,
        "change_type": log_entry.change_type,
        "points": log_entry.points,
        "current_points": m.points,
        "current_total_spent": m.total_spent,
    }


def get_consumption_ranking(db: Session, limit: int = 20) -> list[dict]:
    """消费排行（按累计消费降序）"""
    members = (
        db.query(Member)
        .order_by(desc(Member.total_spent))
        .limit(limit)
        .all()
    )

    result = []
    rank = 0
    for m in members:
        if m.total_spent <= 0:
            continue
        rank += 1
        result.append({
            "rank": rank,
            "id": m.id,
            "name": m.name,
            "phone": m.phone,
            "total_spent": m.total_spent,
            "points": m.points,
        })
    return result
