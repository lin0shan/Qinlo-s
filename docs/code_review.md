# 代码评审记录

本文件按《项目实施方案》4.8.3 归档合并评审结论与门禁执行结果，每次合并评审追加一条记录。

## 1. 分支与发布约定

| 项目 | 口径 |
|---|---|
| 主干 | `main`，受 `.githooks/pre-commit` 保护，禁止直接提交（合并提交除外） |
| 功能分支 | `feature/*`、`fix/*`、`chore/*`，从 `main` 拉出，完成后合并回 `main` |
| 钩子启用 | 克隆后执行一次 `git config core.hooksPath .githooks` |
| 提交门禁 | 禁止直推 main；后端 `ruff check .` 零错误 |
| 合并门禁 | 执行 `scripts\ci.bat`（ruff + mypy + alembic + vue-tsc build），并行 `python backend/tools/smoke_test.py` |
| 标签发布 | 通过合并门禁后打附注标签 `vX.Y.Z`，标签说明写明阶段与验收结论 |

## 2. 基线评审记录（2026-12-23）

| 项目 | 内容 |
|---|---|
| 评审对象 | `v1.0.0` 基线（阶段 0—4 全部功能 + P0/P1/P2 界面与人机交互优化） |
| 分支 / 提交 | `main` 基线提交 |
| 后端静态检查 | `ruff check .` 全部通过（含 `tools/` 冒烟脚本） |
| 前端类型与构建 | `vue-tsc --noEmit -p tsconfig.app.json`、`npm run build` 全部通过 |
| 数据库迁移 | 18 个 Alembic 版本均实现 `upgrade()` 与 `downgrade()`；dev/test 环境升级至 head |
| 冒烟测试 | `python backend/tools/smoke_test.py` 57/57 通过（默认 `http://127.0.0.1:8000/api/v1`，登录获取 JWT） |
| 人工评审清单 | 中文注释与 UTF-8 编码一致；源码无 emoji；34 个路由 `meta.tab`/`meta.group` 齐备；敏感字段脱敏白名单在 `.env.dev/.test/.prod` 一致；供应商令牌仅白名单访问且写操作双端拒绝 |
| 已知阻塞 | `mypy app` 存在 612 项错误（99 个文件），`scripts\ci.bat` 的 mypy 环节暂未通过，列为独立待修项；修复前不得作为正式发版门禁结论 |

## 3. 后续评审追加模板

```text
### YYYY-MM-DD 分支名 -> main
- 变更摘要：
- 静态检查（ruff / mypy / vue-tsc / build）：
- 迁移与冒烟：
- 人工评审要点（安全 / 数据一致性 / 状态机 / 权限）：
- 评审结论：通过 / 有条件通过 / 驳回
```
