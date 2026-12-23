"""报价模板服务

从 backend/templates/{industry}/ 目录读取 JSON 格式的报价模板文件。
模板用于快速填充报价明细，用户可在报价创建页选择模板。
"""

import json

from app.config import BASE_DIR

TEMPLATES_DIR = BASE_DIR / "templates"


def list_template_files(industry: str | None = None) -> list[dict]:
    """列出可用模板文件

    Args:
        industry: 行业筛选（machining/beauty/...），为空则返回全部

    Returns:
        模板信息列表（含文件名、显示名、行业、明细预览）
    """
    result = []
    directories = [TEMPLATES_DIR / industry] if industry else sorted(TEMPLATES_DIR.glob("*"))
    for dir_path in directories:
        if not dir_path.is_dir():
            continue
        industry_name = dir_path.name
        for file_path in sorted(dir_path.glob("*.json")):
            try:
                content = json.loads(file_path.read_text(encoding="utf-8"))
                result.append({
                    "filename": file_path.name,
                    "industry": industry_name,
                    "name": content.get("name", file_path.stem),
                    "items": content.get("items", []),
                    "item_count": len(content.get("items", [])),
                })
            except (json.JSONDecodeError, OSError):
                continue
    return result


def get_template(filename: str, industry: str) -> dict | None:
    """读取指定模板文件内容"""
    file_path = TEMPLATES_DIR / industry / filename
    if not file_path.exists():
        return None
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
