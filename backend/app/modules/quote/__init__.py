"""报价分析系统模块（可选）

报价单 CRUD、报价模板、BOM 模板、报价转工单、报价分析报表。
"""

from app.module_registry import register_module


@register_module
class QuoteModule:
    name = "quote"
    display_name = "报价分析"
    description = "报价单CRUD、报价模板、BOM模板、报价转工单、报价分析报表"
    models = ["Quote", "BomTemplate"]
    routers = ["quote_router", "bom_router", "report_router"]
    frontend_routes = [
        {"path": "/quote/list", "component": "QuotesView"},
        {"path": "/quote/bom", "component": "BomTemplatesView"},
        {"path": "/quote/report", "component": "QuoteReportView"},
    ]
    feature_flag = "ENABLE_QUOTE_MODULE"
    depends_on = ["inventory"]
    is_core = False
