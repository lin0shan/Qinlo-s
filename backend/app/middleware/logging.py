import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.logging import get_logger


class LoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件，记录每个请求的方法/路径/状态/耗时"""

    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration = round((time.time() - start) * 1000, 2)

        logger = get_logger("app")
        logger.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=duration,
            client_ip=request.client.host if request.client else "unknown",
        )
        return response
