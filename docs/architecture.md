# liteframe 架构文档

## 1. 项目概述

liteframe 是一个模块化、可裁剪的轻量级通用业务框架。以进销存 + 任务看板 + 运行日志 + 备份恢复为核心底座，按行业差异插拔会员系统 / 报价分析 / 合同管理 / 权限管理等可选模块。

## 2. 技术栈

| 层 | 选型 | 说明 |
|----|------|------|
| 后端框架 | Python FastAPI 0.110+ | 异步高性能，自动 OpenAPI 文档 |
| ORM | SQLAlchemy 2.0 + Alembic | 迁移规范："只增不改 + downgrade" |
| 数据库 | SQLite（WAL 模式） | 零运维，预留 PostgreSQL 迁移路径 |
| 前端框架 | Vue 3 + TypeScript | Composition API |
| UI 组件库 | Vant 4（移动端） | 移动优先 + PC 响应式 |
| 图表 | ECharts | 报表/看板可视化 |
| 构建工具 | Vite 5 | 快速热更新 + tree-shaking |
| 日志 | structlog + RotatingFileHandler | JSON 结构化，10MB x 5 轮转 |
| 静态检查 | ruff + mypy | 质量门禁 |

## 3. 架构分层

```
+------------------------------------------------------+
|                    可选模块层                          |
|  member(会员)  |  quote(报价)  |  contract(合同)  |  auth(权限)  |
+------------------------------------------------------+
|                    核心模块层                          |
|  inventory(进销存)  |  kanban(看板)  |  logger(日志)  |  backup(备份)  |
+------------------------------------------------------+
|                    基础设施层                          |
|  FastAPI路由  |  SQLite ORM  |  配置(config)  |  部署(PyInstaller)  |
+------------------------------------------------------+
```

## 4. 两阶段模块注册机制

### 第一阶段：import 时收集（自注册）

模块在 `__init__.py` 中使用 `@register_module` 装饰器声明自身信息：

```python
@register_module
class ContractModule:
    name = "contract"
    display_name = "合同管理"
    models = ["Contract"]
    routers = ["contract_router"]
    feature_flag = "ENABLE_CONTRACT_MODULE"
    depends_on = []
    is_core = False
```

此阶段仅收集声明到 `PendingRegistry`，不做校验和实例化。

### 第二阶段：启动时校验 + 注册

`main.py` 启动时调用 `register_modules(app)`：
1. 从 `PendingRegistry` 筛选已启用模块
2. 校验依赖关系（核心依赖缺失 -> 拒绝启动；可选依赖缺失 -> WARNING）
3. 注册路由（核心模块失败 -> 拒绝启动；可选模块失败 -> 跳过 + ERROR）
4. 检测未注册模块目录（WARNING）

### 模块启用控制

通过 `.env` 中 `ENABLED_MODULES` 控制：
```
ENABLED_MODULES=inventory,kanban,logger,backup,member,quote,contract,auth
```

## 5. 中间件链

| 序号 | 中间件 | 职责 |
|:---:|--------|------|
| 1 | CORS | 跨域处理（开发模式，从 settings 读取） |
| 2 | LoggingMiddleware | 请求日志 + request_id 注入 + 敏感字段脱敏 |
| 3 | AuthMiddleware | 三层认证：白名单放行 -> 云端 ACCESS_KEY 校验 -> 本地 LOCAL_TOKEN 校验 -> 用户 JWT 认证 |

### AuthMiddleware 策略

- 白名单路径（/docs、/health、/uploads 等）-> 直接放行
- 云端模式 -> 校验 X-Access-Key
- 本地模式 -> 非本机写操作校验 X-Local-Token
- auth 模块启用 + 写操作 -> JWT 校验（查看者 403，操作员不可管理用户）
- GET 请求无论是否登录均放行

## 6. 数据库

### 连接配置

- SQLite WAL 模式（`PRAGMA journal_mode=WAL`）
- 外键约束强制启用（`PRAGMA foreign_keys=ON`）
- `check_same_thread=False`（FastAPI 异步环境）
- 表结构通过 Alembic 迁移管理，不使用 `create_all`

### 迁移链

```
001_init_inventory -> 002_invoice_cost -> 003_kanban -> 004_backup
  -> 005_member -> 006_quote -> 007_diff_reason -> 008_contract -> 009_auth (head)
```

迁移规范：
- 只增加表/列，不修改已有结构（如遇修改需求用 batch mode）
- 每个迁移必须有 downgrade
- `env.py` 必须导入所有模块模型（确保 autogenerate 检测完整）

## 7. API 设计

### 路由前缀规范

```
/api/v1/{module}/{resource}
```

| 模块 | 前缀 | 实现位置 |
|------|------|---------|
| 进销存 | /api/v1/inventory/ | app/core/inventory/routers/ |
| 看板 | /api/v1/kanban/ | app/core/kanban/routers/ |
| 日志 | /api/v1/logger/ | app/core/logger/routers/ |
| 备份 | /api/v1/backup/ | app/core/backup/routers/ |
| 会员 | /api/v1/member/ | app/modules/member/routers/ |
| 报价 | /api/v1/quote/ | app/modules/quote/routers/ |
| 合同 | /api/v1/contract/ | app/modules/contract/routers/ |
| 权限 | /api/v1/auth/ | app/modules/auth/routers/ |
| 系统 | /api/v1/health, /api/v1/settings | app/main.py |

### 系统端点

| 端点 | 方法 | 说明 |
|------|------|------|
| /api/v1/health | GET | 健康检查（版本/DB/磁盘/运行时长/启用模块/disk_warning） |
| /api/v1/settings | GET/PUT | 系统设置（模块开关[冷重启]/备份计划[热更新]/日志级别[热更新]） |

## 8. 前端架构

### 导航机制

`App.vue` 通过 `router.getRoutes()` 过滤 `meta.tab === true` 的路由生成导航：

- PC 端（>=1280px）：左侧深色侧边栏
- 移动端（<1280px）：底部 Vant TabBar

路由通过 `import()` 懒加载，编译期 tree-shaking 剔除未使用模块。

### 目录结构

```
frontend/src/
├── App.vue                 # 主布局（双模式导航）
├── main.ts                 # 应用入口
├── router/index.ts         # 路由（meta.tab 控制导航可见性）
├── composables/            # 组合式函数
└── views/
    ├── core/               # 核心模块视图
    │   ├── inventory/      # 材料/采购/发票/成本/流水
    │   ├── kanban/         # 看板/工单/步骤/照片
    │   ├── logger/         # 操作日志
    │   └── backup/         # 备份恢复
    └── modules/            # 可选模块视图（懒加载）
        ├── member/         # 会员管理
        ├── quote/          # 报价/BOM/分析
        ├── contract/       # 合同管理
        └── auth/           # 登录/用户管理
```

## 9. 性能边界

| 指标 | 支持范围 | 超限处理 |
|------|---------|---------|
| 单材料库存流水 | <= 10 万条 | 输出告警，建议启用预聚合或迁移 PostgreSQL |
| SQLite 并发连接 | <= 10 | 应用层 retry_on_busy 重试（最多 3 次，间隔 200ms） |
| 备份文件大小 | <= 2GB | 超限时分卷打包 |
| 图片上传 | 单张 <= 10MB，压缩至 800px/80% 质量 | 超限拒绝 |

## 10. 工程化工具

| 工具 | 用途 | 命令 |
|------|------|------|
| CI 流水线 | 一键质量检查 | `scripts\ci.bat` |
| 质量门禁 | ruff + mypy + alembic | `python scripts/quality_gate.py` |
| 迁移回滚 | 备份 + 降级 + 验证 | `python scripts/rollback.py` |
| 数据库迁移 | 升级到最新 | `alembic upgrade head` |
| 代码格式化 | ruff | `ruff check --fix .` |