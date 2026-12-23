"""扫码入库与库存预警模块。

阶段 3 基础设施模块，始终注册；复用库存批次、FIFO、库存流水、离线队列与 AI 数据链。
"""
from app.module_registry import register_module


@register_module
class WarehouseModule:
    name = "warehouse"
    display_name = "扫码入库与库存预警"
    description = "仓库库位、扫码入库、异常、盘点调拨、库存预警与周转报表"
    routers = [
        "warehouses",
        "barcodes",
        "receiving",
        "stock",
        "alerts",
        "reports",
    ]
    is_core = True
