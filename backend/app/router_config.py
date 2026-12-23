"""路由模块清单（单一数据源）

main.py / PyInstaller spec / build_installer.py 共同引用此文件，
避免三处重复维护路由列表。
"""

# 路由模块列表：(模块名, 路由属性名)
ROUTER_MODULES: list[tuple[str, str]] = [
    ("products", "router"),
    ("orders", "router"),
    ("inventory", "router"),
    ("members", "router"),
    ("shipments", "router"),
    ("sync", "router"),
    ("reports", "router"),
    ("backup", "router"),
    ("settings_router", "router"),
    ("import_router", "router"),
]
