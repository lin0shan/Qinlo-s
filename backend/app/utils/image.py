"""图片处理工具

提供图片压缩和保存功能。
filename 经 Path().name sanitize 防止路径遍历。
"""

import io
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.config import settings


def compress_image(file_bytes: bytes, sub_dir: str, filename: str) -> str:
    """压缩并保存图片，返回相对路径

    Args:
        file_bytes: 原始图片字节
        sub_dir: 子目录（如 "products/123" 或 "kanban/steps/45"）
        filename: 原始文件名（经 sanitize 取纯文件名，防止路径遍历）

    Raises:
        UnidentifiedImageError: 图片格式无法识别
        ValueError: 图片数据损坏
    """
    # sanitize filename：取纯文件名，防止路径遍历攻击
    safe_filename = Path(filename).name

    upload_dir = settings.UPLOADS_DIR / sub_dir
    upload_dir.mkdir(parents=True, exist_ok=True)

    try:
        img = Image.open(io.BytesIO(file_bytes))
    except UnidentifiedImageError:
        raise ValueError("图片格式无法识别或文件已损坏")

    # RGB 转换（处理 RGBA/PNG）
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    # 等比例缩放
    if img.width > settings.IMAGE_MAX_WIDTH:
        ratio = settings.IMAGE_MAX_WIDTH / img.width
        new_height = int(img.height * ratio)
        img = img.resize((settings.IMAGE_MAX_WIDTH, new_height), Image.LANCZOS)

    save_path = upload_dir / safe_filename
    img.save(save_path, "JPEG", quality=settings.IMAGE_QUALITY, optimize=True)

    return f"/uploads/{sub_dir}/{safe_filename}"
