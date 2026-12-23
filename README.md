# Qinlo-s

**轻量化通用商业助手**

源于轻络（Qinlo）——为微型企业和个体经营者提供轻便可靠的库存与销售管理服务。经迭代升级后，打造为模块化、可裁剪的通用商业框架，按行业差异插拔功能模块。

## 技术栈

| 层 | 选型 |
|----|------|
| 后端 | Python 3.11 + FastAPI + SQLAlchemy 2.0 |
| 数据库 | SQLite（WAL 模式）+ Alembic 迁移 |
| 前端 | Vue 3 + TypeScript + Vite |
| UI | Vant 4（移动优先） + 原生 table（PC 表格） |
| 工程化 | ruff + mypy(strict) + CI 流水线 + 质量门禁 |

## 快速开始

### 环境要求

- Python >= 3.11
- Node.js >= 18

### 安装

```bash
# 后端
cd backend
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head

# 前端
cd frontend
npm install
```

### 启动

```bash
# 一键启动（含首次运行引导）
start-all.bat

# 或分别启动
cd backend && python run.py    # 后端 :8000
cd frontend && npm run dev     # 前端 :5173
```

- 后端 API 文档：http://localhost:8000/docs
- 前端开发页面：https://localhost:5173

### 默认用户

首次启动时自动创建 admin 用户，密码随机生成并打印在控制台。

## 模块系统

### 分层架构

```
+------------------------------------------------------+
|                    可选模块层                          |
|  member(会员) | quote(报价) | contract(合同) | auth(权限)  |
+------------------------------------------------------+
|                    核心模块层（不可裁剪）                 |
|  inventory(进销存) | kanban(看板) | logger(日志) | backup(备份) |
+------------------------------------------------------+
|                    基础设施层                          |
|  FastAPI路由 | SQLite ORM | 配置 | 部署 |
+------------------------------------------------------+
```

### 行业预设

| 行业 | 模块组合 |
|------|---------|
| beauty（美妆） | inventory, kanban, logger, backup, member |
| machining（机械加工） | inventory, kanban, logger, backup, quote, contract |
| retail（零售） | inventory, kanban, logger, backup, member |

通过 `.env` 中 `ENABLED_MODULES` 自由组合，核心模块必装。

### 两阶段注册机制

1. **import 阶段**：模块通过 `@register_module` 装饰器向 `PendingRegistry` 登记自身信息（零依赖、不校验）
2. **启动阶段**：`main.py` 读取配置筛选已启用模块，校验依赖并注册路由
   - 核心模块校验失败 -> 拒绝启动
   - 可选模块校验失败 -> 记录日志并跳过

## 项目结构

```
├── backend/
│   ├── app/
│   │   ├── main.py              # 应用入口
│   │   ├── config.py            # 全局配置 + 行业枚举
│   │   ├── database.py          # 数据库连接
│   │   ├── module_registry.py   # 两阶段模块注册
│   │   ├── middleware/          # 认证 + 日志中间件
│   │   ├── core/               # 核心模块（inventory/kanban/logger/backup）
│   │   ├── modules/            # 可选模块（member/quote/contract/auth）
│   │   └── utils/              # 工具函数
│   ├── alembic/                # 数据库迁移版本
│   ├── run.py                  # 启动入口
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── router/             # 路由配置
│       ├── views/core/         # 核心模块视图
│       └── views/modules/      # 可选模块视图（懒加载）
├── scripts/
│   ├── ci.bat                  # CI 流水线
│   ├── quality_gate.py         # 质量门禁
│   └── rollback.py             # 数据库迁移回滚
├── docs/
│   ├── architecture.md         # 架构文档
│   ├── checklist.md            # 开发检查清单
│   └── adr/index.md            # 架构决策记录
├── REQUIREMENTS.md             # 依赖清单
└── start-all.bat               # 一键启动
```

## 配置说明

复制 `.env.example` 为 `.env`，主要配置项：

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `DEPLOY_MODE` | 部署模式（local/cloud） | local |
| `ENABLED_MODULES` | 启用模块列表 | inventory,kanban,logger,backup |
| `INDUSTRY` | 行业标识（beauty/machining/retail） | 空 |
| `AUTH_MODE` | 认证模式（optional/mandatory） | optional |
| `CORS_ORIGINS` | CORS 允许来源 | http://localhost:5173 |

## 工程化

```bash
# 运行 CI 流水线（ruff + mypy + alembic + vue-tsc build）
scripts\ci.bat

# 数据库迁移回滚
python scripts\rollback.py --steps 1
```

## 文档

- [架构文档](docs/architecture.md)
- [架构决策记录](docs/adr/index.md)
- [开发检查清单](docs/checklist.md)
- [依赖清单](REQUIREMENTS.md)