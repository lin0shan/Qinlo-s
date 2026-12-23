"""完工照片 API

照片上传（Pillow 压缩）、照片列表、照片删除
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.core.kanban.models.task_photo import TaskPhoto
from app.core.kanban.models.task_step import TaskStep
from app.database import get_db
from app.logging import get_logger
from app.utils.image import compress_image

logger = get_logger("operations")

router = APIRouter(prefix="/api/v1/kanban", tags=["任务看板-照片"])


@router.post("/steps/{step_id}/photos", status_code=201)
async def upload_photo(
    step_id: int,
    file: UploadFile = File(...),
    remark: str = Form(default=""),
    db: Session = Depends(get_db),
):
    """上传完工照片（Pillow 压缩）"""
    step = db.query(TaskStep).filter(TaskStep.id == step_id).first()
    if not step:
        raise HTTPException(404, detail="步骤不存在")

    file_bytes = await file.read()
    try:
        sub_dir = f"kanban/steps/{step_id}"
        file_path = compress_image(file_bytes, sub_dir, file.filename or "photo.jpg")
    except ValueError as e:
        raise HTTPException(400, detail=str(e))

    try:
        photo = TaskPhoto(
            task_step_id=step_id,
            file_path=file_path,
            remark=remark,
        )
        db.add(photo)
        db.flush()

        # 更新步骤的 photo_count
        step.photo_count = (step.photo_count or 0) + 1

        db.commit()
        db.refresh(photo)
        logger.info("photo_uploaded", step_id=step_id, photo_id=photo.id)
        return {"id": photo.id, "file_path": file_path, "message": "上传成功"}
    except Exception:
        db.rollback()
        raise


@router.get("/steps/{step_id}/photos")
def list_photos(step_id: int, db: Session = Depends(get_db)):
    """照片列表"""
    photos = (
        db.query(TaskPhoto)
        .filter(TaskPhoto.task_step_id == step_id)
        .order_by(TaskPhoto.uploaded_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "file_path": p.file_path,
            "remark": p.remark,
            "uploaded_at": p.uploaded_at.isoformat() if p.uploaded_at else None,
        }
        for p in photos
    ]


@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: int, db: Session = Depends(get_db)):
    """删除照片（同时删除文件）"""
    photo = db.query(TaskPhoto).filter(TaskPhoto.id == photo_id).first()
    if not photo:
        raise HTTPException(404, detail="照片不存在")

    # 删除文件
    file_full_path = settings.APP_ROOT / photo.file_path.lstrip("/")
    if file_full_path.exists():
        file_full_path.unlink()

    try:
        # 更新步骤的 photo_count
        step = db.query(TaskStep).filter(TaskStep.id == photo.task_step_id).first()
        if step and step.photo_count > 0:
            step.photo_count -= 1

        db.delete(photo)
        db.commit()
        logger.info("photo_deleted", photo_id=photo_id)
        return {"message": "删除成功"}
    except Exception:
        db.rollback()
        raise
