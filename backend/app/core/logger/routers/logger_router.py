"""操作日志查看 API

读取 operations.log（JSON Lines 格式），提供搜索/筛选/导出。
"""

import json

from fastapi import APIRouter, Query, Response

from app.config import settings

router = APIRouter(prefix="/api/v1/logger", tags=["运行日志"])


def _read_operations_log() -> list[dict]:
    """读取 operations.log，解析 JSON Lines 格式"""
    log_file = settings.LOGS_DIR / "operations.log"
    if not log_file.exists():
        return []

    results = []
    for line in log_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            results.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return results


@router.get("/operations")
def list_operations(
    keyword: str = Query(None, description="全文搜索关键词"),
    action: str = Query(None, description="按操作类型筛选"),
    start_date: str = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(None, description="结束日期 YYYY-MM-DD"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """操作日志列表（筛选 + 全文搜索）"""
    logs = _read_operations_log()

    # 按操作类型筛选
    if action:
        logs = [log for log in logs if log.get("event") == action or log.get("message") == action]

    # 按时间筛选
    if start_date:
        logs = [log for log in logs if log.get("timestamp", "") >= start_date]
    if end_date:
        logs = [log for log in logs if log.get("timestamp", "") <= end_date + "T23:59:59"]

    # 全文搜索
    if keyword:
        kw = keyword.lower()
        logs = [log for log in logs if kw in json.dumps(log, ensure_ascii=False).lower()]

    # 倒序（最新在前）
    logs.reverse()

    total = len(logs)
    start = (page - 1) * page_size
    items = logs[start:start + page_size]

    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/export")
def export_operations():
    """导出操作日志（JSON 格式）"""
    logs = _read_operations_log()
    logs.reverse()
    content = json.dumps(logs, ensure_ascii=False, indent=2).encode("utf-8")
    return Response(
        content=content,
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=operations_export.json"},
    )


@router.get("/actions")
def list_actions():
    """获取所有操作类型（用于筛选下拉）"""
    logs = _read_operations_log()
    actions = sorted(set(
        log.get("event") or log.get("message", "")
        for log in logs
        if log.get("event") or log.get("message")
    ))
    return {"actions": actions}
