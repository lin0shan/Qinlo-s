# 配置项清单

所有配置项通过 `.env` 文件或环境变量设置，`config.py` 启动时校验必填项。

## 必填项

| 配置项 | 说明 | 默认值 | 校验规则 |
|--------|------|--------|---------|
| DEPLOY_MODE | 部署模式 | local | local / cloud，cloud 模式下 ACCESS_KEY 必填 |
| ENABLED_MODULES | 启用模块（逗号分隔） | inventory,kanban,logger,backup | 核心模块必装 |

## 可选配置

### 基础设施

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| DB_PATH | 数据库路径（空则使用默认） | "" |
| HOST | 服务监听地址 | 0.0.0.0 |
| PORT | 服务监听端口 | 8000 |
| CORS_ORIGINS | CORS 允许来源（逗号分隔） | "" |

### 认证

| 配置项 | 说明 | 默认值 | 生效方式 |
|--------|------|--------|---------|
| ACCESS_KEY | 云端访问密钥 | "" | 冷重启 |
| LOCAL_TOKEN | 本地令牌（空则自动生成持久化） | "" | 冷重启 |
| AUTH_WHITELIST | 认证白名单路径（逗号分隔） | /api/v1/health,/api/v1/settings,/docs,/openapi.json,/uploads | 冷重启 |
| AUTH_MODE | 认证模式 | optional | 冷重启 |

### 模块与行业

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| INDUSTRY | 行业标识（beauty/machining/retail） | "" |
| SENSITIVE_FIELDS | 敏感字段白名单（逗号分隔，日志脱敏用） | phone,id_card,password,token,access_key |

### 图片

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| IMAGE_MAX_WIDTH | 图片压缩最大宽度 | 800 |
| IMAGE_QUALITY | 图片压缩质量 | 80 |

### 备份

| 配置项 | 说明 | 默认值 | 生效方式 |
|--------|------|--------|---------|
| BACKUP_RETENTION | 备份保留份数 | 30 | 热更新 |
| BACKUP_PASSWORD | 备份加密密码（空则不加密） | "" | 热更新 |

## 行业预设

在 `config.py` 中通过 `INDUSTRY_PRESETS` 定义快捷配置：

| 行业 | 模块组合 |
|------|---------|
| beauty（美妆） | inventory, kanban, logger, backup, member |
| machining（机械加工） | inventory, kanban, logger, backup, quote, contract |
| retail（零售） | inventory, kanban, logger, backup, member |

## 行业字段标签映射

`INDUSTRY_FIELD_LABELS` 定义 material 表 `industry_attr1/2` 在不同行业的显示名称：

| 行业 | attr1 | attr2 |
|------|-------|-------|
| beauty | 品牌 | 色号 |
| machining | 材质 | 钢号 |
| retail | 品牌 | 尺码 |

## .env 示例

```env
DEPLOY_MODE=local
ENABLED_MODULES=inventory,kanban,logger,backup
INDUSTRY=machining
```