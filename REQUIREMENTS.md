# 项目依赖清单

## 系统环境

| 依赖 | 最低版本 | 说明 |
|------|---------|------|
| Python | 3.11 | 后端运行时 |
| Node.js | 18 | 前端构建与开发服务器 |

## Python 依赖 (backend/requirements.txt)

| 包名 | 最低版本 | 用途 |
|------|---------|------|
| fastapi | 0.110.0 | 异步 Web 框架 |
| uvicorn[standard] | 0.29.0 | ASGI 服务器 |
| sqlalchemy | 2.0.0 | ORM 数据库操作 |
| alembic | 1.13.0 | 数据库迁移管理 |
| pydantic | 2.0.0 | 数据校验与序列化 |
| pydantic-settings | 2.0.0 | 环境变量配置管理 |
| structlog | 24.0.0 | JSON 结构化日志 |
| python-multipart | 0.0.9 | 文件上传表单解析 |
| pillow | 10.0.0 | 图片压缩处理 |
| python-barcode | 0.15.0 | 条码生成 |
| openpyxl | 3.1.0 | Excel 读写 |
| pandas | 2.0.0 | 数据分析与报表 |
| apscheduler | 3.10.0 | 定时任务调度 |
| pystray | 0.19.0 | 系统托盘控制 |
| bcrypt | 4.0.0 | 密码哈希 |
| pyjwt | 2.8.0 | JWT 令牌签发与校验 |

安装命令: `pip install -r backend/requirements.txt`

## Node.js 运行时依赖

| 包名 | 最低版本 | 用途 |
|------|---------|------|
| vue | 3.5.39 | 前端框架 (Composition API) |
| vue-router | 4.6.4 | 前端路由 |
| pinia | 2.3.1 | 状态管理 |
| vant | 4.10.0 | 移动端 UI 组件库 |
| echarts | 5.5.0 | 图表可视化 |
| sortablejs | 1.15.0 | 拖拽排序 |

## Node.js 开发依赖

| 包名 | 最低版本 | 用途 |
|------|---------|------|
| typescript | 5.6.2 | 类型检查 |
| vite | 6.0.5 | 构建工具 |
| @vitejs/plugin-vue | 5.2.1 | Vue SFC 编译 |
| vite-plugin-pwa | 1.3.0 | PWA 离线支持 |
| vue-tsc | 2.1.10 | 模板类型检查 |
| selfsigned | 5.5.0 | 自签名 SSL 证书生成 |

安装命令: `cd frontend && npm install`