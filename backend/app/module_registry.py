"""两阶段模块注册机制

第一阶段（import 时收集）：模块在 __init__.py 中使用 @register_module 装饰器，
将自身声明登记到 PendingRegistry。此阶段仅收集声明，不做校验和实例化。

第二阶段（启动时校验）：main.py 调用 register_modules(app)，从 PendingRegistry
筛选已启用模块，执行全量校验（模型/路由/Flag/依赖），注册路由。
核心模块校验失败 -> 拒绝启动；可选模块校验失败 -> 跳过 + ERROR。
"""

import importlib
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import FastAPI

from app.config import settings
from app.logging import get_logger

# 核心模块名称集合（校验失败时拒绝启动）
CORE_MODULE_NAMES = {"inventory", "kanban", "logger", "backup"}


@dataclass
class ModuleInfo:
    """模块声明信息"""
    name: str
    display_name: str
    description: str = ""
    models: list[str] = field(default_factory=list)
    routers: list[str] = field(default_factory=list)
    frontend_routes: list[dict] = field(default_factory=list)
    feature_flag: str = ""
    depends_on: list[str] = field(default_factory=list)
    is_core: bool = False
    _cls: type | None = None


class PendingRegistry:
    """模块声明收集中心（第一阶段：import 时收集）"""

    _modules: dict[str, ModuleInfo] = {}

    @classmethod
    def register(cls, module_cls: type) -> ModuleInfo:
        """注册模块声明"""
        info = ModuleInfo(
            name=module_cls.name,
            display_name=module_cls.display_name,
            description=getattr(module_cls, "description", ""),
            models=getattr(module_cls, "models", []),
            routers=getattr(module_cls, "routers", []),
            frontend_routes=getattr(module_cls, "frontend_routes", []),
            feature_flag=getattr(module_cls, "feature_flag", ""),
            depends_on=getattr(module_cls, "depends_on", []),
            is_core=getattr(module_cls, "is_core", False),
            _cls=module_cls,
        )
        cls._modules[info.name] = info
        return info

    @classmethod
    def get_all(cls) -> dict[str, ModuleInfo]:
        return cls._modules

    @classmethod
    def get(cls, name: str) -> ModuleInfo | None:
        return cls._modules.get(name)

    @classmethod
    def clear(cls):
        cls._modules = {}


def register_module(cls: type) -> type:
    """模块注册装饰器（第一阶段：import 时收集声明）

    用法：
        @register_module
        class MemberModule:
            name = "member"
            display_name = "会员系统"
            ...
    """
    PendingRegistry.register(cls)
    return cls


def register_modules(app: FastAPI):
    """第二阶段：启动时校验并注册模块路由

    流程：
    1. 导入所有模块的 __init__.py（触发 @register_module 收集）
    2. 检测未注册模块目录（WARNING）
    3. 校验依赖关系
    4. 逐一注册路由：核心模块失败 -> 拒绝启动；可选模块失败 -> 跳过 + ERROR
    """
    logger = get_logger("app")
    err_log = logging.getLogger("errors")

    # 第一阶段：导入所有模块，触发 @register_module 收集
    _import_all_modules()

    # 检测未注册模块
    _check_unregistered_modules(logger)

    # 第二阶段：校验并注册
    enabled = settings.enabled_modules_list
    registry = PendingRegistry.get_all()

    # 校验已启用模块是否已注册
    for mod_name in enabled:
        if mod_name not in registry:
            if mod_name in CORE_MODULE_NAMES:
                raise RuntimeError(f"核心模块 {mod_name} 已启用但未注册，拒绝启动")
            err_log.error(f"可选模块 {mod_name} 已启用但未注册，跳过加载")

    # 依赖校验
    _validate_dependencies(enabled, registry, logger)

    # 注册路由
    registered = []
    # 基础设施模块始终注册，不依赖 ENABLED_MODULES
    register_names = list(dict.fromkeys(enabled + ["supplier", "ai_data", "settlement", "approval", "procurement", "warehouse"]))
    for mod_name in register_names:
        info = registry.get(mod_name)
        if info is None:
            continue
        try:
            _register_module_routes(app, info, logger)
            registered.append(mod_name)
        except Exception as e:
            if info.is_core:
                raise RuntimeError(f"核心模块 {mod_name} 路由注册失败: {e}") from e
            err_log.error(f"可选模块 {mod_name} 路由注册失败，跳过: {e}")

    logger.info("modules_registered", enabled=registered)


def _import_all_modules():
    """导入所有模块的 __init__.py，触发 @register_module 收集

    核心模块在 app.core.{name}，可选模块在 app.modules.{name}。
    模块尚未实现时 ImportError 静默跳过（开发阶段逐步实现）。
    """
    for mod_name in CORE_MODULE_NAMES:
        try:
            importlib.import_module(f"app.core.{mod_name}")
        except ImportError:
            pass

    # 供应商协同、AI 数据链、对账结算、组织审批、采购协同与仓储是基础设施，随应用始终注册，不受 ENABLED_MODULES 开关控制
    for infra_name in ("supplier", "ai_data", "settlement", "approval", "procurement", "warehouse"):
        try:
            importlib.import_module(f"app.core.{infra_name}")
        except ImportError:
            pass

    for mod_name in ["member", "quote", "contract", "auth"]:
        try:
            importlib.import_module(f"app.modules.{mod_name}")
        except ImportError:
            pass


def _check_unregistered_modules(logger: Any):
    """检测存在但未使用 @register_module 的模块目录

    扫描 core/ 和 modules/ 目录，若存在未注册的模块子目录，输出 WARNING。
    """
    base = Path(__file__).parent
    dirs_to_check = [
        (base / "core", "app.core"),
        (base / "modules", "app.modules"),
    ]

    for dir_path, pkg_prefix in dirs_to_check:
        if not dir_path.exists():
            continue
        for sub in dir_path.iterdir():
            if not sub.is_dir() or sub.name.startswith("_"):
                continue
            if sub.name not in PendingRegistry.get_all():
                logger.warning(
                    f"未注册模块: {pkg_prefix}.{sub.name}"
                    "（缺少 @register_module 装饰器）"
                )


def _validate_dependencies(
    enabled: list[str], registry: dict[str, ModuleInfo], logger: Any
):
    """校验模块依赖关系

    核心模块依赖缺失 -> 拒绝启动；可选模块依赖缺失 -> WARNING（关联功能不可用）。
    """
    for mod_name in enabled:
        info = registry.get(mod_name)
        if info is None:
            continue
        for dep in info.depends_on:
            if dep not in enabled:
                if info.is_core:
                    raise RuntimeError(
                        f"核心模块 {mod_name} 依赖 {dep} 未启用，拒绝启动"
                    )
                logger.warning(
                    f"可选模块 {mod_name} 依赖 {dep} 未启用，关联功能将不可用"
                )


def _register_module_routes(app: FastAPI, info: ModuleInfo, logger: Any):
    """注册模块路由

    routers 列表中的每个元素是路由模块名，实际路由对象位于：
    - 核心模块: app.core.{name}.routers.{router_name}，取 router 属性
    - 可选模块: app.modules.{name}.routers.{router_name}，取 router 属性
    """
    pkg_prefix = f"app.core.{info.name}" if info.is_core else f"app.modules.{info.name}"

    for router_name in info.routers:
        full_path = f"{pkg_prefix}.routers.{router_name}"
        mod = importlib.import_module(full_path)
        router = getattr(mod, "router", None)
        if router is None:
            raise AttributeError(f"{full_path} 中未找到 router 对象")
        app.include_router(router)
        logger.info("route_registered", module=info.name, router=router_name)
