# 检查清单 (Checklist)

## 新模块开发

- [ ] 在 `backend/app/modules/{name}/` 下创建标准目录结构（models / services / routers / schemas）
- [ ] 在 `__init__.py` 中使用 `@register_module` 声明模块信息
- [ ] 创建 Alembic 迁移文件（`alembic revision -m "描述"`）
- [ ] 迁移文件写入 upgrade 和 downgrade 逻辑
- [ ] 在 `env.py` 中导入新模块模型（`from app.modules.{name}.models import *`）
- [ ] 执行 `alembic upgrade head` 验证迁移可执行
- [ ] 在 `.env` 中添加模块到 ENABLED_MODULES
- [ ] 创建前端视图组件（`frontend/src/views/modules/{name}/`）
- [ ] 在 `frontend/src/router/index.ts` 中添加路由（设置 meta.title / meta.icon）
- [ ] 如需显示在主导航中，设置 `meta.tab: true`
- [ ] 前后端联动测试 CRUD 和边界条件

## 代码合并前

- [ ] `ruff check .` 通过
- [ ] `mypy app` 无新增错误
- [ ] `alembic upgrade head` 可执行且版本正确
- [ ] `alembic downgrade -1` 可回滚且 upgrade head 恢复
- [ ] 前端 `npm run build` 通过
- [ ] 手动验证所有启用模块 API 正常响应

## 发布前

- [ ] 所有 Alembic 迁移已执行（`alembic current` 显示 head）
- [ ] 质量门禁全部通过（`scripts\ci.bat`）
- [ ] `.env.example` 更新（如有新增配置项）
- [ ] `requirements.txt` 版本号确认
- [ ] 前端构建产物验证

## 灾难恢复

- [ ] 数据库备份（`data/rollback_backups/` 最新备份时间 < 24h）
- [ ] 回滚流程验证（`python scripts/rollback.py -1`）
- [ ] 恢复后健康检查通过（`/api/v1/health` 返回 status: ok）
- [ ] 所有模块 API GET 返回 200