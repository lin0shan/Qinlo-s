"""用户管理服务"""
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.logging import get_logger
from app.modules.auth.models.user import User
from app.modules.auth.schemas import UserCreate, UserUpdate
from app.modules.auth.services.auth_service import hash_password

logger = get_logger("operations")


def get_user_by_username(db: Session, username: str) -> User | None:
    """按用户名查询"""
    return db.query(User).filter(User.username == username).first()


def create_user(db: Session, data: UserCreate) -> User:
    """创建用户"""
    user = User(
        username=data.username,
        password_hash=hash_password(data.password),
        display_name=data.display_name,
        role=data.role,
        org_id=data.org_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("user_created", username=user.username, role=user.role)
    return user


def list_users(db: Session) -> list[dict]:
    """用户列表"""
    users = db.query(User).order_by(desc(User.created_at)).all()
    return [
        {
            "id": u.id,
            "username": u.username,
            "display_name": u.display_name,
            "role": u.role,
            "org_id": u.org_id,
            "status": u.status,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


def update_user(db: Session, user_id: int, data: UserUpdate) -> User | None:
    """更新用户"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None

    update_data = data.model_dump(exclude_unset=True)
    if "password" in update_data and update_data["password"]:
        update_data["password_hash"] = hash_password(update_data["password"])
        del update_data["password"]

    for key, value in update_data.items():
        setattr(user, key, value)

    db.commit()
    db.refresh(user)
    logger.info("user_updated", username=user.username)
    return user


def delete_user(db: Session, user_id: int) -> bool:
    """删除用户"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return False

    db.delete(user)
    db.commit()
    logger.info("user_deleted", user_id=user_id)
    return True


def ensure_admin_user(db: Session):
    """确保 admin 用户存在，不存在则创建（密码打印到控制台）"""
    existing = get_user_by_username(db, "admin")
    if existing:
        return

    import secrets
    password = secrets.token_hex(6)
    admin = User(
        username="admin",
        password_hash=hash_password(password),
        display_name="管理员",
        role="管理员",
    )
    db.add(admin)
    db.commit()
    print("\n  [权限管理] 默认管理员已创建")
    print("    用户名: admin")
    print(f"    密码:   {password}")
    print("    请登录后立即修改密码\n")
