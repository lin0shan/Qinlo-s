# 主数据字段字典（冻结版）

本字典是阶段 0 的冻结交付物，作为后续所有业务功能的字段口径基准。代码模型字段必须与本字典一致；新增字段必须伴随 Alembic 迁移，且 downgrade 可用。

| 项目 | 内容 |
|------|------|
| 版本号 | MD-1.0 |
| 冻结日期 | 2026-12-22 |
| 对应迁移 | 001 — 012（`012_freeze_master_data` 为冻结版本） |
| 冻结范围 | 物料、供应商、仓库、库位、用户 |
| 待补范围 | 组织（见第 7 节） |

**变更规则**：冻结后字段只增不改、不删。物料编码规则与供应商结算口径属于业务约束，不可变更；确需变更须走书面评估并升级主数据版本。

## 1. 物料（material）

| 字段 | 类型 | 必填 | 默认 | 口径说明 |
|------|------|------|------|----------|
| id | Integer | 是 | 自增 | 技术主键，不参与业务 |
| code | String(50) | 是 | 无 | 物料编码，业务唯一键，生成后永不变更 |
| barcode | String(100) | 否 | 空 | 物料条码，建索引，非主键；用于扫码识别 |
| name | String(200) | 是 | 无 | 物料名称 |
| spec | String(100) | 否 | 空 | 规格，不参与编码 |
| industry_attr1 | String(100) | 否 | 空 | 行业特征 1，显示名称由 `INDUSTRY_FIELD_LABELS` 映射 |
| industry_attr2 | String(100) | 否 | 空 | 行业特征 2，显示名称由 `INDUSTRY_FIELD_LABELS` 映射 |
| category | String(50) | 否 | 空 | 分类，可配置 |
| unit | String(20) | 是 | 个 | 计量单位 |
| sale_price | Float | 否 | 0 | 售价，非纯加工场景可不填 |
| safety_stock | Integer | 否 | 0 | 安全库存预警阈值 |
| remark | Text | 否 | 空 | 备注 |
| created_at | DateTime | 否 | now | 创建时间 |
| updated_at | DateTime | 否 | now | 更新时间，自动维护 |

## 2. 物料编码规则（冻结口径）

| 项目 | 规则 |
|------|------|
| 结构 | 2 位大类前缀 + 6 位流水号，共 8 位，例如 `RM000001` |
| 大类前缀 | 固定枚举：`RM` 原材料、`ST` 标准件、`AU` 辅料、`SF` 半成品、`FG` 成品 |
| 流水号 | 按大类独立递增，从 `000001` 起 |
| 字符限制 | 大写字母 + 数字，禁用易混淆字符 `O/0/I/1/L/S/5` |
| 变更约束 | 编码为业务唯一键，发出后永不变更；规格、材质、供应商、价格等属性变化不换码 |
| 生成方式 | `app/core/inventory/services/code_service.py`；`MaterialCreate.code` 留空时按 `prefix` 自动生成 |
| 一物多码 | 供应商码、旧系统码、客户码通过独立映射表关联，不占用本编码（阶段 2 补建） |

## 3. 供应商（supplier）

| 字段 | 类型 | 必填 | 默认 | 口径说明 |
|------|------|------|------|----------|
| id | Integer | 是 | 自增 | 技术主键 |
| name | String(200) | 是 | 无 | 供应商名称 |
| contact | String(100) | 否 | 空 | 联系人 |
| phone | String(30) | 否 | 空 | 电话，日志脱敏 |
| tax_no | String(50) | 否 | 空 | 税号 |
| lead_days | Integer | 否 | 0 | 采购提前期（天），用于智能提醒下单 |
| settlement_method | String(20) | 否 | 月结 | 结算方式，当前固定月结 |
| payment_terms_days | Integer | 否 | 30 | 账期天数，自开票日起算 |
| invoice_title | String(200) | 否 | 空 | 开票抬头 |
| invoice_tax_no | String(50) | 否 | 空 | 开票税号 |
| bank_name | String(100) | 否 | 空 | 开户行 |
| bank_account | String(100) | 否 | 空 | 银行账号，展示脱敏，日志不记录完整账号 |
| remark | Text | 否 | 空 | 备注 |

## 4. 结算口径（冻结口径）

| 项目 | 口径 |
|------|------|
| 结算方式 | 月结（固定枚举，当前仅此一种） |
| 账期起点 | 开票日 `invoice_date` |
| 到期日 | 开票日 + `payment_terms_days`（默认 30 天） |
| 逾期判断 | 今天 > 到期日；到期日当天不算逾期 |
| 计算实现 | `app/core/inventory/services/payment_terms.py` 的 `calc_due_date()` 与 `is_overdue()` |

## 5. 仓库与库位

### 仓库（warehouse）

| 字段 | 类型 | 必填 | 默认 | 口径说明 |
|------|------|------|------|----------|
| id | Integer | 是 | 自增 | 技术主键 |
| code | String(50) | 是 | 无 | 仓库编码，唯一 |
| name | String(100) | 是 | 无 | 仓库名称 |
| address | String(200) | 否 | 空 | 地址 |
| created_at | DateTime | 否 | now | 创建时间 |

### 库位（location）

| 字段 | 类型 | 必填 | 默认 | 口径说明 |
|------|------|------|------|----------|
| id | Integer | 是 | 自增 | 技术主键 |
| warehouse_id | Integer | 是 | 无 | 所属仓库，外键指向 warehouse.id |
| code | String(50) | 是 | 无 | 库位编码，唯一，扁平格式如 `A-01-03-02` |
| capacity | Integer | 否 | 0 | 容量 |
| created_at | DateTime | 否 | now | 创建时间 |

## 6. 用户（user）

| 字段 | 类型 | 必填 | 默认 | 口径说明 |
|------|------|------|------|----------|
| id | Integer | 是 | 自增 | 技术主键 |
| username | String(50) | 是 | 无 | 用户名，唯一，登录标识 |
| password_hash | String(200) | 是 | 无 | 密码哈希，禁止明文存储 |
| display_name | String(100) | 否 | 空 | 显示名称 |
| role | String(20) | 否 | 查看者 | 角色：管理员/操作员/查看者 |
| status | String(10) | 否 | 启用 | 状态：启用/禁用 |
| created_at | DateTime | 否 | now | 创建时间 |

首次启动由 `ensure_admin_user()` 自动创建管理员账号，初始密码随机打印到日志，登录后须立即修改。

## 7. 组织（待补）

方案将组织列为五类主数据之一，但现有代码库无组织模型，本版本不包含该表。当前 MVP 的审批链按金额/类别生效，不依赖组织维度，故不阻塞阶段 0。组织模型在阶段 2 审批链细化时与用户归属一并定义，届时升级主数据版本，不反向修改本版字段。

## 8. 阶段 0 新增支撑表

以下表非五类主数据，但属于冻结版本一并交付的表结构，后续功能依赖这些口径。

### 状态变更历史（entity_status_log）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | Integer | 是 | 自增主键 |
| entity_type | String(50) | 是 | 实体类型 |
| entity_id | Integer | 是 | 实体 ID |
| from_status | String(50) | 否 | 前状态 |
| to_status | String(50) | 是 | 后状态 |
| operator | String(50) | 否 | 操作人 |
| created_at | DateTime | 否 | 变更时间，建索引 |

### 催办记录（follow_up_record）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | Integer | 是 | 自增主键 |
| doc_type | String(50) | 是 | 单据类型 |
| doc_id | Integer | 是 | 单据 ID |
| method | String(50) | 否 | 催办方式 |
| contact | String(100) | 否 | 对接人 |
| reply | Text | 否 | 供应商回复 |
| operator | String(50) | 否 | 操作人 |
| created_at | DateTime | 否 | 催办时间 |

### 供应商访问令牌（supplier_token）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | Integer | 是 | 自增主键 |
| token | String(64) | 是 | 随机令牌，唯一，建索引 |
| supplier_id | Integer | 是 | 供应商 ID |
| doc_type | String(50) | 是 | 单据类型，如 purchase_plan |
| doc_id | Integer | 是 | 单据 ID |
| expires_at | DateTime | 是 | 过期时间，默认 7 天 |
| revoked | Integer | 否 | 是否撤销：0 否、1 是 |
| sent_at | DateTime | 否 | 采购人员标记已发送时间 |
| created_at | DateTime | 否 | 创建时间 |

### 采购单新增字段（purchase_order）

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| promised_date | DateTime | 否 | 承诺交期，自动催办依据 |
| actual_date | DateTime | 否 | 实际到货日，及时率统计依据 |

采购单 `status` 口径统一为：待入库 / 已入库 / 待核对 / 已核对。

## 9. 冻结验证记录

| 验证项 | 结果 |
|--------|------|
| ruff 静态检查 | 0 error |
| Python 语法编译 | 通过 |
| 12 个 Alembic 迁移 | 全部可升可降（012 已实测 downgrade → upgrade） |
| 编码生成 | RM000001 → RM000002 按大类独立递增，非法前缀被拦截 |
| 账期计算 | 开票日 2026-12-01 + 30 天 = 2026-12-31，当天不判逾期 |
| 三环境隔离 | dev/test 数据位于 `data/{env}/`，prod 位于 `data/`，已验证 |
