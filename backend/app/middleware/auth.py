from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings


class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件

    三层策略（按优先级）：

    1. 白名单路径 → 直接放行（health/docs/uploads 等）
    2. 云端模式 → 校验 ACCESS_KEY
    3. 本地模式 → 非本机写操作校验 LOCAL_TOKEN
    4. 用户认证（auth 模块启用时）→ GET 放行，写操作需 JWT
    """

    WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
    AUTH_WHITELIST_EXTRA = ["/api/v1/auth/login"]

    # 前端静态资源（生产模式由 FastAPI 托管）：登录页需先加载这些资源才能展示，
    # 用精确路径放行，避免 "/" 前缀误放行所有 API。
    FRONTEND_STATIC = {
        "/", "/index.html", "/favicon.svg", "/icons.svg", "/manifest.webmanifest",
        "/sw.js", "/pwa-192x192.png", "/pwa-512x512.png",
    }

    @classmethod
    def _is_frontend_static(cls, path: str) -> bool:
        return (
            path in cls.FRONTEND_STATIC
            or path.startswith("/assets/")
            or path.startswith("/icons/")
        )

    @staticmethod
    def _is_localhost(request: Request) -> bool:
        host = request.client.host if request.client else ""
        return host in ("127.0.0.1", "::1", "localhost")

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # 白名单路径直接放行
        for whitelist_path in settings.auth_whitelist_list:
            if path.startswith(whitelist_path):
                return await call_next(request)

        # 前端静态资源（生产托管）放行 GET，保证登录页可加载
        if request.method == "GET" and self._is_frontend_static(path):
            return await call_next(request)

        # 供应商令牌链接：仅放行外部访问端点（GET /token/{token}），
        # 内部管理端点（/tokens）仍需认证，避免令牌绕过管理接口
        if path.startswith("/api/v1/supplier/token/") and request.method == "GET":
            return await call_next(request)

        # 对账单令牌链接：外部查看与确认端点放行，端点内部校验令牌与 doc_type，
        # 内部管理端点（/settlement/statements、/settlement/payments）仍需认证
        if path.startswith("/api/v1/settlement/supplier/token/"):
            return await call_next(request)

        # 采购订单令牌链接：查看、接单、打印、发货、变更请求均通过令牌校验，端点内部绑定供应商身份
        if path.startswith("/api/v1/procurement/supplier/token/"):
            return await call_next(request)

        # auth 模块启用时的额外放行路径
        for extra in self.AUTH_WHITELIST_EXTRA:
            if path == extra:
                return await call_next(request)

        # 云端模式：全局校验 ACCESS_KEY
        if settings.DEPLOY_MODE == "cloud":
            if not settings.ACCESS_KEY:
                return JSONResponse(status_code=500, content={"detail": "服务端未配置 ACCESS_KEY"})
            access_key = request.headers.get("X-Access-Key") or request.query_params.get("key")
            if access_key != settings.ACCESS_KEY:
                return JSONResponse(status_code=401, content={"detail": "未授权：请提供有效的 ACCESS_KEY"})
            return await call_next(request)

        # 本地模式：非本机写操作需校验 LOCAL_TOKEN
        if settings.LOCAL_TOKEN and request.method in self.WRITE_METHODS and not self._is_localhost(request):
            token = request.headers.get("X-Local-Token") or request.query_params.get("token")
            if token != settings.LOCAL_TOKEN:
                return JSONResponse(status_code=401, content={"detail": "未授权：请提供有效的 LOCAL_TOKEN"})

        # 用户认证层（auth 模块启用时生效）
        # optional：未登录只读，写操作需 JWT；mandatory：所有请求都需 JWT
        auth_enabled = "auth" in settings.enabled_modules_list
        auth_required = auth_enabled and settings.AUTH_MODE == "mandatory"
        needs_auth = auth_required or (auth_enabled and request.method in self.WRITE_METHODS)
        if needs_auth:
            try:
                from app.modules.auth.services.auth_service import verify_token
                token = request.headers.get("Authorization", "").replace("Bearer ", "")
                if not token:
                    return JSONResponse(status_code=401, content={"detail": "未登录：请先登录"})
                payload = verify_token(token)
                if not payload:
                    return JSONResponse(status_code=401, content={"detail": "登录已过期：请重新登录"})
                # 查看者无写入权限
                if payload["role"] == "查看者":
                    return JSONResponse(status_code=403, content={"detail": "权限不足：查看者无写入权限"})
                # 操作员不能管理用户
                if payload["role"] == "操作员" and path.startswith("/api/v1/auth/users"):
                    return JSONResponse(status_code=403, content={"detail": "权限不足：仅管理员可管理用户"})
                request.state.user = payload
            except ImportError:
                pass

        return await call_next(request)
