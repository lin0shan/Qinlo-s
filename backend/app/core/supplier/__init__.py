"""供应商协同（核心基础设施）

令牌链接通道：供应商零注册，通过微信链接完成订单查看与回执。
身份来源在 SupplierContext 抽象，后期登录渠道复用同一业务服务。
"""
from app.module_registry import register_module


@register_module
class SupplierModule:
    name = "supplier"
    display_name = "供应商协同"
    description = "令牌链接、接单回执、标签打印、发货登记（身份来源可替换）"
    models = ["SupplierToken"]
    routers = ["supplier_router"]
    frontend_routes = []
    feature_flag = ""
    depends_on = []
    is_core = True
