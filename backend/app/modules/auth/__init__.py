"""权限管理系统模块（可选）

中间件全局拦截 + 路由声明放行。
未登录只读，写操作需登录。V1.0 仅功能级权限。
"""

from app.module_registry import register_module


@register_module
class AuthModule:
    name = "auth"
    display_name = "权限管理"
    description = "用户管理、角色管理、操作权限控制（功能级）"
    models = ["User"]
    routers = ["auth_router", "user_router"]
    frontend_routes = [
        {"path": "/auth/login", "component": "LoginView"},
        {"path": "/auth/users", "component": "UserManagementView"},
    ]
    feature_flag = "ENABLE_AUTH_MODULE"
    depends_on = []
    is_core = False
