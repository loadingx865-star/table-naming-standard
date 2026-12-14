# 数仓开发规范（当前项目版 v1.9）

> 来源：《德华兔宝宝 BI 系统建设项目-技术蓝图方案设计》3.2 数仓开发实施方案（2026-12-02 读取）。
> 定位：**当前 BI 项目的数仓开发唯一标准**。`physical-naming.md`、`ddl-standard.md` 中 `purchase_amt`、`_at` 以及 `ods_<源系统>_<源表>` 无后缀写法属于历史供应链 Excel 项目，不得用于本项目新表。**仅 ODS 表名保留 `_rt/_di/_df` 刷新策略后缀；DIM/DWD/DWS/ADS 表名和视图名均不带刷新策略或 `_view` 后缀。**
> 本文保留 3.2 原文确定的内容，并补齐原文未展开的 ODS 加载、ETL/调度、DDL、审计字段、字典与治理规则。

## 一、目的与优先级

统一数据接口、数仓对象、字段、ETL 程序和调度作业的命名，确保：

1. 外部系统接口与内部数仓模型职责清晰；
2. EAS、SIE、PLM、SCM 等来源可识别、可追溯；
3. 表名能表达数据层级、业务对象和数据粒度；
4. 源接口变更不直接影响数仓业务模型；
5. 数据字典、数据血缘、问题排查和运维交接清晰。

**冲突处理**：本文与技能内旧文件冲突时，本文优先；旧文件只保留为历史供应链 Excel 迁移参考。

## 二、核心原则

- **分层命名**：数仓表使用 `ods_` / `dim_` / `dwd_` / `dws_` / `ads_`。
- **英文命名**：数据库对象和字段使用英文，不使用中文表名或中文字段名。
- **大小写**：对象和字段统一小写 `snake_case`。
- **业务含义优先**：名称表达业务对象，不照搬源系统冗长技术名。
- **同义词统一**：数量统一 `qty`，金额统一 `amount`，不并存 `qty/quantity`、`amount/amt`。
- **必要信息原则**：只保留层级、来源、业务对象、粒度、用途，避免过长；表名不得超过 64 字符。

## 三、数据分层

| 分层 | 名称 | 内容 | 治理要求 |
|---|---|---|---|
| ODS | 贴源层 | 业务系统原始数据落地，保持原貌 | 保留原始状态，不做业务加工，用于追溯与对账 |
| DIM | 公共维度层 | 跨主题复用的主数据/维度 | 统一编码、名称、层级；缓慢变化维度标明版本 |
| DWD | 明细层 | 清洗、标准化、维度退化后的明细事实 | 统一编码与口径，形成可复用明细事实表 |
| DWS | 汇总层 | 面向主题的公共汇总 | 按主题域公共汇总，服务多场景复用，减少重复计算 |
| ADS | 应用层 | 面向看板/报表/指标的应用数据集 | 直接支撑 BI 消费，按场景定制 |

原则：质量问题尽量在 ODS/DWD 拦截，不在 ADS 反复修补。ODS 不承担业务口径，DWD 起统一口径。

## 四、业务系统与主题编码

### 4.1 业务系统

| 业务系统 | 英文简写 | 说明 |
|---|---|---|
| 赛意 | `sie` | SIE 业务系统 |
| 财务金蝶 EAS | `eas` | 金蝶财务 |
| 产品生命周期管理 | `plm` | PLM |
| 供应链管理 | `scm` | SCM |

> 新增来源系统必须先登记简写，不得临时使用 `sys1`、`src`、`jdbc` 等泛化词。

### 4.2 业务主题

| 业务主题 | 英文简写 |
|---|---|
| 订单主题 | `order` |
| 财务主题 | `fin` |
| 供应主题 | `sc` |

> 新增主题先登记；一个主题只能有一个简写。

## 五、表名规范

### 5.1 ODS 贴源层

格式：

```text
ods_<source_system>_<schema_name>_<table_name>_<rt|di|df>
```

规则：

- `source_system`：取第四节业务系统简写（`sie/eas/plm/scm`）。
- `schema_name`：源库/schema 名，小写；保留源系统含义，不翻译成业务名。
- `table_name`：源表名，小写；保留源表原名，不改变表意。
- **边界去重**：如果 `table_name` 开头的 token 与 `schema_name` 末尾 token 相同，删除 `table_name` 中重复的前缀 token，保留 `schema_name` 完整：
  - `tbb_oms` + `oms_order_info` → `tbb_oms_order_info`
  - `srm` + `srm_purchase_order` → `srm_purchase_order`
  - `tbb_ipc` + `ipc_order_quota_config` → `tbb_ipc_order_quota_config`
  - 去重只处理边界，不删除表名内部的业务词；去重后为空则保留原表名。
- 去重后的目标表名与完整源 `schema.table` 的映射必须写入数据字典，保证可追溯；不得因为去重丢失源表信息。
- **必须且只能以 `_rt`、`_di` 或 `_df` 结尾**：
  - `_rt`：实时表，按 CDC/实时同步策略写入；
  - `_di`：增量表，按业务键/批次增量写入或 Upsert；
  - `_df`：全量表，每次写入源表完整快照。
- 表名后缀必须与 ETL 实际加载方式一致。同一源表如果同时保留多种加载语义，应建多张表并分别命名，不能共用一个表名。
- ODS 不建业务别名表；业务口径在 DIM/DWD 完成。
- 表名示例：

```text
ods_eas_kingdee_t_im_saleissuebill_df
ods_sie_tbb_oms_order_info_di
ods_scm_srm_purchase_order_di
```

> 上例中 `tbb_oms`、`srm` 是 schema 名；`oms_order_info`、`srm_purchase_order` 是源表名，按边界去重后不出现 `_oms_oms`、`_srm_srm`。实际 `source_system` 归属需按源系统登记确认。`ods_rpa_amazon_gl_po_order_di` 这类旧项目命名不得继续使用；无 `_di/_df` 的 ODS 表名也不合规。

### 5.2 DIM 公共维度层

格式：

```text
dim_<dimension_object>
```

示例：

```text
dim_sku
dim_supplier
dim_customer
dim_warehouse
dim_date
```

规则：

- 维度对象用单数、稳定业务词；不使用 `dim_sku_table`、`dim_t_sku`。
- 维度表名不带 `_df/_di/_rt/_view` 后缀；表注释简洁说明维度作用，加载方式与 SCD 类型写入元数据和设计文档。
- 需要区分类型时用 `dim_<object>_<type>`，如 `dim_customer_dealer`；不得用数字后缀。
- SCD2 维度必须包含 `is_current`、`valid_from`、`valid_to`，见 7.3。

### 5.3 DWD 明细层

格式：

```text
dwd_<business_object>_<data_desc>_<grain_or_type>
```

示例：

```text
dwd_fin_gross_margin_detail
dwd_order_sales_order_detail
dwd_sc_purchase_order_detail
```

规则：

- `business_object` 用主题/对象简写：`order`、`fin`、`sc`，或已登记的业务对象。
- `data_desc` 用业务含义，不用源表技术名；多词用 `_`。
- `grain_or_type` 建议取值：`detail`（事务明细）、`fact`（事实表）、`snapshot`（周期快照）；汇总粒度放 DWS。
- 表名不带 `_di/_df/_rt/_view` 后缀；TABLE/VIEW 类型由数据库对象类型识别，加载方式写入元数据和设计文档；表注释只简洁说明表作用。
- 一个 DWD 表只表达一个业务对象、一个粒度；不得把多个主题混在一张表。

### 5.4 DWS 汇总层

格式：

```text
dws_<business_subject>_<data_desc>_<time_grain>_summary
```

时间粒度：

| 值 | 含义 |
|---|---|
| `daily` | 日 |
| `weekly` | 周 |
| `monthly` | 月 |
| `quarterly` | 季 |
| `yearly` | 年 |

示例：

```text
dws_fin_gross_margin_monthly_summary
dws_order_delivery_daily_summary
```

规则：`time_grain` 只能取上表；汇总表必须写明统计期间/日期与维度组合。表名不带 `_di/_df/_rt/_view` 后缀，不能用后缀代替 `time_grain`，也不能只写 `_monthly` 而省略 `summary`。

### 5.5 ADS 应用层

格式：

```text
ads_<business_subject>_<data_desc>_<purpose>
```

用途：

| 值 | 含义 |
|---|---|
| `report` | 报表数据集 |
| `analysis` | 专项分析数据集 |
| `wide` | 应用宽表 |

示例：

```text
ads_fin_expense_detail_report
ads_order_delivery_analysis
```

规则：ADS 只服务明确场景，不建"万能宽表"；同一指标多场景时优先复用 DWS，不在 ADS 复制口径。表名和视图名均不带 `_di/_df/_rt/_view` 后缀，刷新方式写入元数据。

### 5.6 禁止的表名

- ODS 表名缺少 `_rt/_di/_df` 后缀，或 DIM/DWD/DWS/ADS 表名/视图名仍带 `_di/_df/_rt/_view` 后缀
- `_full_df`、`_inc`、`_tmp`、`_bak`、`_copy`、`_old`、`_new`（`_full_df` 是双重后缀）
- 数字后缀表达版本/口径（`_v2`、`_1`、`_di2`）
- 中文、拼音、驼峰、连字符、空格
- 源系统技术名直接堆叠且不可读（除 ODS 保留源 schema/table 外）

## 六、字段命名规范

### 6.1 基本规则

- 全小写 `snake_case`；英文单词，不用中文、拼音。
- 字段必须表达“对象 + 语义 + 类型后缀”，不得只写 `id`、`code`、`name`、`status`。
- 同一概念只用一个词：`qty` 不写 `quantity`，`amount` 不写 `amt`，`number` 不写 `no` 以外另造词。
- 字段名不得与数据库保留字冲突（`order`、`group`、`desc`、`key`、`index`、`status`）；必要时加对象前缀。
- 禁止数字后缀表达口径；仅事件次序（`delivery_date_1`）可作为受控例外。

### 6.2 标准后缀

| 含义 | 后缀 | 示例 | 说明 |
|---|---|---|---|
| 代理键 | `_key` | `sku_key` | 数仓生成的代理键 |
| 源/内部记录标识 | `_id` | `source_order_id` | 源系统记录 ID，不等于业务编码 |
| 业务编码 | `_code` | `warehouse_code` | 主数据编码 |
| 业务单号 | `_no` | `invoice_no` | 单据号 |
| 名称 | `_name` | `channel_name` | 展示名称 |
| 描述 | `_desc` | `item_desc` | 长描述 |
| 数量 | `_qty` | `sales_qty` | 计量数量，单位另列 |
| 金额 | `_amount` | `sales_amount` | 金额，不可用 `_amt` |
| 单价 | `_price` | `unit_price` | 单价 |
| 成本 | `_cost` | `unit_cost` | 成本 |
| 比率 | `_rate` | `tax_rate` | 存小数，`0.13`=13% |
| 百分比 | `_pct` | `margin_pct` | 存百分数数值，`13.00`=13%，不带 `%` |
| 日期 | `_date` | `posting_date` | 仅日期 |
| 日期时间 | `_time` | `create_time` | 含时分秒；不用 `datetime/timestamp/dt` |
| 状态 | `_status` | `sync_status` | 必须带对象主体 |
| 布尔值 | `is_` 前缀 | `is_current` | 不使用 `_flag` |

补充受控后缀（必须先在数据字典登记）：

- `_count`：计数（笔/单/条），如 `order_count`；数量仍用 `_qty`。
- `_days`：天数，如 `delay_days`。
- `_rank`：排名，如 `margin_rank`。
- `_type` / `_level` / `_category`：类型/等级/分类，如 `order_type`、`customer_level`。

### 6.3 比率与百分比

- `_rate` 字段存 0–1 小数（`0.9560` 表示 95.6%），用于计算。
- `_pct` 字段存 0–100 数值（`95.60` 表示 95.6%），用于报表展示。
- 两者都不得存 `%` 字符串；同一指标只能选一种，并在数据字典写明。
- 金额/数量不得用 `float/double` 表达，必须 `decimal`（见第九节）。

### 6.4 日期时间

- 仅日期用 `_date`；含时分秒用 `_time`。
- 同一项目不混用 `datetime`、`timestamp`、`dt` 作为字段后缀。
- 统一时区（建议 Asia/Shanghai），ODS 保留源格式时用 `varchar` 并在注释标记 `源格式`；DWD 起转标准类型。

### 6.5 审计字段（补充）

ODS/DWD/DWS 表必须保留加载审计字段；ADS 表如直接物化也保留：

```sql
etl_time  DATETIME  NULL DEFAULT NULL COMMENT 'ETL处理时间'
```

硬性规则：

- **只保留 `etl_time` 一个审计字段**，不增加 `etl_batch_id` 或其他批次标识；大数据量按 `etl_time` 时间区分每次加载。
- `etl_time` **必须是 CREATE TABLE 字段清单的最后一行**，排在所有业务字段之后、`UNIQUE KEY`/约束之前；不得插在字段中间。
- 默认值为空（`NULL`），由 ETL 在写入时赋值；正常加载完成后不应留空，空值可用于识别未完成/异常加载。
- `etl_time` 是加载时间，不是业务日期；不得参与业务唯一键，也不得用业务日期列替代。
- 字段不可省略；即使当前加载程序暂不赋值，也必须保留该列，后续补齐。

## 七、模型与粒度规范（补充）

### 7.1 事实与维度

- 事实表：一行一个业务事件或快照，必须声明粒度；度量字段用 `_qty/_amount/_cost`。
- 维度表：一行一个维度成员；代理键 `_key`、业务编码 `_code` 分离。
- 退化维度：只保留必要编码/名称，不把维度全字段复制进事实表。
- 多值属性拆桥接表，不塞进主表逗号串。

### 7.2 粒度声明

每张 DWD/DWS/ADS 表仍必须声明粒度，但**写入 SQL 文件头、设计文档和元数据，不写入表 COMMENT**。文件头示例：

```text
一行代表：<维度1> + <维度2> + ...；统计周期：<date/month/...>
```

示例：`一行代表：订单号+明细行号；统计周期：日`。

表 COMMENT 只使用简洁的中文作用说明，不拼接粒度、加载方式、对象类型、刷新频率或源表路径，也不带结尾分号。标准示例：

```text
dim_supplier：供应商维度表
dwd_sc_purchase_order_detail：采购订单明细事实表
dws_sc_purchase_supply_monthly_summary：采购供货月度汇总表
ads_sc_hardware_supply_detail_report：五金供应明细登记表数据集（1028/1029 共用）
```

该规则适用于后续新建表和正式环境迁移；字段 COMMENT 仍逐字使用对应 Excel 字段名。

### 7.3 缓慢变化维度

- SCD1：覆盖更新，保留 `update_time`。
- SCD2：保留 `is_current`、`valid_from`、`valid_to`；同一业务键只能有一条 `is_current=1`。
- 维度版本不得用表名 `_v2` 表达，版本进字段/分区或独立快照表。

### 7.4 DWD 复用与合并原则（一个业务对象一张 DWD）

DWD 是公共明细资产，按“**业务对象 + 粒度**”建，**不按“报表”建**。新建报表先查是否已有同粒度 DWD，能共用绝不新建第二张。后续不允许“新增一张报表就新建一张 DWD”。

1. **复用判定（三条全满足即复用同一 DWD）**：① 粒度一致（一行代表同样的业务对象组合，如“采购订单+采购明细”）；② 源表为子集/超集关系（某报表少关联一张表，不代表要新表）；③ 无冲突业务过滤（DWD 本就不承载报表过滤）。
2. **缺字段用拼接新增，不新建表**：优先从该 DWD 已 JOIN 的表中补列（如采购明细 DWD 已 JOIN 采购订单，补 `purchaser_id`、`product_category` 仅多取几列，零额外关联成本）；确需新关联时再评估命中率后加 JOIN。
3. **业务差异下沉 ADS**：各报表不同的过滤条件、常量列（如订单类型固定 `''`）、运行期函数（如 `now()`）、报表专属派生，全部在 ADS 生成；DWD 保持全量最细粒度，只留 `delete_flag` 技术过滤。
4. **关联取“最大公约数”，不得丢行**：共用型 DWD 的 JOIN 必须保证不丢任何报表需要的行。`INNER JOIN` 会丢行——典型如 1028 的 DWD 曾 `INNER JOIN srm_plan_schedule`，丢掉 1.65% 无排期采购订单，导致无法服务需要全量订单的 1029。共用型应改 `LEFT JOIN` + 命中标记列（如 `is_schedule_matched`），需要排期约束的报表在 ADS 里加 `is_schedule_matched = 1`。
5. **改造已上线 DWD 的纪律**：加列、改 JOIN 类型属于结构变更——先做影响评估与数据验证（如先验证“1028 口径内无排期订单 = 0”，才敢把排期 INNER 改 LEFT JOIN），取得授权后执行，并重跑全部下游报表对账，记录变更与影响范围。
6. **命名**：一个业务对象只有一张 DWD，不为报表单独建 `dwd_xxx_report`；多报表差异只在 ADS 体现。

> **案例（1028 / 1029 共用 `dwd_sc_purchase_order_detail`）**：1028 五金供应明细与 1029 外协五金供应明细，粒度同为“采购订单 + 采购明细”，1029 源表是 1028 子集（少一张计划排期表），故共用一张 DWD。改造内容：补 `purchaser_id`、`product_category` 两列 + `is_schedule_matched` 排期命中标记，排期关联由 `INNER JOIN` 改 `LEFT JOIN`。影响验证：实测 1028 口径（APPROVED + 主单 + 三基地 + WJ）22,973 单中无排期 = 0，改后 1028 结果不变；1029 在同一 DWD 上按自身口径（如 `product_category='HARDWARE'`）在 ADS 过滤。收益：只维护一份采购明细 DWD（全量约 3697 万行级），服务 1028、1029 及后续门板、整木采购登记报表。

### 7.5 ADS 复用与合并原则（一个数据集一张 ADS）

ADS 是按“**业务域 + 数据集粒度**”建的应用数据集。同粒度、源表成子集/超集、字段成并集关系的多张报表，**共用一个 ADS，不按报表各建一张**。新建报表先查是否已有同粒度 ADS，能共用绝不新建第二张。

1. **复用判定（三条全满足即合并）**：① 粒度一致（一行代表同样的业务对象组合，如“采购订单+采购明细”）；② 源表为子集/超集关系（某报表少关联一张表，不构成新表理由）；③ 字段为“共有 + 各自专属”的并集关系，无无法并存的语义冲突。
2. **字段取并集，专属字段留空**：共有字段只保留一列；某报表专属字段在其他报表的数据行置 `NULL`。并集后字段顺序仍按“业务键 → 维度 → 时间 → 度量 → 状态/标记 → `etl_time`”。
3. **来源标识列入主键**：合并 ADS 必须增加 `report_code` 列（存报表号，如 `'1028'`/`'1029'`），并写入 `UNIQUE KEY`。同一业务键在不同报表口径下会重复出现，`report_code` 是区分它们的必要组成，缺它会导致口径互相覆盖。
4. **业务差异按 `report_code` 分支落地**：各报表不同的过滤条件、常量列、运行期函数（如 `now()`）、报表专属派生，全部在 ADS 装载 SQL 中按 `report_code` 分支实现；DWD 仍保持全量最细粒度，不承载任何报表口径。
5. **中文 COMMENT 冲突处理（2026-12-14 用户拍板）**：合并后一张物理表的一个字段只能有一个中文 COMMENT。冲突时**物理字段 COMMENT 一律沿用样板报表（先建、已上线那张）的 Excel 字段名**，不新增、不拼接、不改字；其他报表对该字段的展示名，**在该报表的取数 SQL 中用 `AS` 别名逐字对齐其自身 Excel**，不回改物理备注。
   - 案例：`sales_order_code` 物理 COMMENT 取 1028 的“销售/客户单号”；1029 取数 SQL 写 `sales_order_code AS '销售/来源单号'`，其余冲突字段（`settlement_amount`=合计、`ext_remark`=下单备注）同理。
   - 该规则只解决“一张表多个展示名”的落地冲突，不改变任何报表的对外展示口径。
6. **命名沿用，不触发改名**：合并沿用已上线 ADS 表名，**不新建、不 `ALTER TABLE RENAME`**；表 COMMENT 由单报表说明扩展为覆盖多报表的简洁作用说明（仍遵守 7.2，不拼粒度/加载方式/后缀）。定义与粒度写入文件头、设计文档和元数据。
7. **改造已上线 ADS 的纪律**：合并属于结构变更——先验证样板报表原结果不变、两报表按 `report_code` 隔离互不污染，取得授权后再执行，并重跑全部合并报表的对账，记录变更与影响范围。
8. **不适用合并的情形**：粒度不同、源表无子集/超集关系、字段存在无法留空共存的语义冲突时，不合并，各建 ADS。

> **案例（1028 / 1029 合并 ADS）**：1028 五金供应明细与 1029 外协五金供应明细共用一张 `ads_sc_hardware_supply_detail_report`（沿用 1028 已上线表名，不改名）。字段取两表并集：`sales_order_code`、`settlement_amount`、`ext_remark` 等 13 个共有字段，1028 专属 9 列、1029 专属 5 列；新增 `report_code` 并写入 UNIQUE KEY（`report_code` + `purchase_order_id` + `purchase_order_detail_id`）。1028 口径行按 `report_code='1028'` 走既有 4 条过滤，1029 口径行按 `report_code='1029'` 走自身口径。三个中文名冲突字段的物理 COMMENT 沿用 1028（销售/客户单号、合计、下单备注），1029 取数用别名对齐。收益：一张 ADS 同时服务两张报表，避免“一个报表一张 ADS”的重复物化与口径分叉。

## 八、ODS 加载与 ETL 规范（补充）

### 8.0 ODS 复用原则（一个源表一张 ODS）

ODS 按**源系统源表**建，不按报表建。多张报表依赖同一源表时，必须共用同一张 ODS 表，禁止按报表复制 `ods_xxx_1028`、`ods_xxx_1029` 等副本。

1. 公共 ODS 必须保留源表全量字段和全部业务数据，只做 `delete_flag` 等贴源同步所必需的技术处理；不得写入任何报表业务过滤。
2. 报表差异（业务状态、品类、基地、供应商类别、常量列、运行期函数、派生指标）下沉到 DWD/ADS，不反向污染 ODS。
3. 某报表少用一张源表，不构成新建 ODS 的理由；该表仍由需要它的报表共用。
4. 共用 ODS 的刷新策略和表名后缀以该源表在《SIE报表SQL涉及源表汇总.xlsx》中的策略为准，不随单个报表的实时/非实时属性改变。

> 案例：1028 五金供应明细与 1029 外协五金供应明细共用 `ods_sie_srm_purchase_order_rt`、`ods_sie_srm_purchase_order_detail_rt`、`ods_sie_srm_slc_supplier_info_df`；1028 额外使用的 `ods_sie_srm_plan_schedule_rt` 也保持公共表，不为 1029 另建副本。前提是采购明细 ODS 必须全量贴源，不能用 1028 早期的抽样数据服务 1029。

### 8.1 ODS 加载方式

ODS 表名必须以 `_rt` / `_di` / `_df` 结尾，后缀就是加载语义契约：

- **`_rt` 实时**：按 CDC/实时同步策略写入。
- **`_df` 全量**：每次抽取源表当前快照，覆盖/重建同一 ODS 表；用 `etl_time` 区分每次加载。
- **`_di` 增量**：按源表更新时间/递增键抽取；同业务键按源系统语义覆盖或追加。
- 同一 ODS 表不得同时承担多种加载语义；需要多种模式时建多张表，分别以 `_rt`、`_di`、`_df` 结尾。
- 后缀必须与 ETL 实际加载方式一致；不得只改表名不改加载逻辑。
- ODS 不做业务清洗、不去重成指标、不计算百分比；只做必要的编码/类型保留与审计字段补充。

### 8.2 ETL 程序命名

```text
etl_<source_system>_<target_object>_<load_mode>
```

- `source_system`：`sie/eas/plm/scm`
- `target_object`：目标表名去掉层前缀，保留业务对象
- `load_mode`：`full` / `inc`；必须分别对应目标表后缀 `_df` / `_di`

示例：

```text
etl_sie_oms_order_info_inc
etl_eas_kingdee_saleissuebill_full
etl_scm_srm_purchase_order_inc
```

### 8.3 调度作业命名

```text
job_<business_subject>_<target_object>_<schedule_grain>
```

示例：

```text
job_order_oms_order_info_daily
job_fin_gross_margin_monthly
job_sc_purchase_order_hourly
```

调度作业名必须与表名/ETL 程序可对应；临时补数作业加 `_backfill_<yyyymmdd>`，不得覆盖正式作业名。

### 8.4 数据接口命名

```text
if_<source_system>_<business_object>_<direction>
```

`direction`：`in`（外部进数仓）、`out`（数仓出外部）。示例：`if_eas_invoice_in`、`if_sie_order_out`。

## 九、DDL 与物理落地（补充）

- 字段类型：编码/文本用 `VARCHAR(n)`；金额/成本/单价用 `DECIMAL(18,2)` 或 `DECIMAL(18,4)`；比率用 `DECIMAL(9,6)`；日期 `DATE`；时间 `DATETIME`；布尔 `TINYINT(1)`。禁 `FLOAT/DOUBLE` 存金额。
- 字段顺序：业务键 → 维度 → 时间 → 度量 → 状态/标记 → `etl_time`；`etl_time` 固定最后一行，不增加批次字段。
- 每表必须有主键/业务唯一键；主键列 `NOT NULL`，不得用无业务意义的自增 `id` 代替业务唯一约束。
- 每表必须有表注释和字段注释；表 COMMENT 简洁说明表作用（标准示例见 7.2），不写粒度、加载方式、对象类型或“详见文档”；字段注释写中文业务含义，ADS 字段 COMMENT 逐字对齐对应 Excel 字段名。
- 分区：事实/明细按业务日期或统计日期分区；汇总按统计期间分区；分区键必须在主键中（MySQL 约束）。
- 字符集：`utf8mb4`；排序规则按数据库统一，不在单表随意指定。
- 表名、字段名全部小写；标识符统一反引号；不使用中文别名作为物理列名。
- 真实 DDL 必须先经测试库执行、样例数据校验、重复跑批幂等验证，再进生产。

## 十、数据字典、血缘与变更

1. 每张表登记：表名、分层、主题、粒度、来源系统/schema/table、加载方式、负责人、更新频率、保留周期。
2. 每个字段登记：字段名、中文名、类型、精度、枚举/码表、是否必填、口径、来源字段。
3. 字段/表改名必须同步更新：DDL、ETL、调度、数据字典、血缘、下游报表；不得只改数据库。
4. 源接口变更不得直接改 DWD/ADS 口径；先在 ODS 兼容，再在 DWD 做版本化迁移。
5. 临时表/中间表使用 `tmp_` 前缀并设置清理周期，不得进入正式数据字典。
6. 新增主题/来源系统/后缀必须先登记，不得临时命名。

## 十一、评审清单

- [ ] 表名层级、来源系统、schema、对象、粒度符合第五节
- [ ] ODS 表名以 `_rt/_di/_df` 结尾且与加载方式一致；DIM/DWD/DWS/ADS 表名和视图名不带 `_di/_df/_rt/_view` 后缀
- [ ] 没有 `_full_df`、`_inc`、`_tmp` 等额外后缀
- [ ] DWD/DWS/ADS 的名称表达对象、描述、粒度/用途
- [ ] 字段全部小写 snake_case，无中文/拼音/驼峰
- [ ] 金额用 `_amount`，数量用 `_qty`，日期/时间用 `_date`/`_time`
- [ ] 没有裸 `id`、`code`、`name`、`status`
- [ ] 比率/百分比存储口径明确，未混用
- [ ] 表注释简洁说明表作用、无粒度/加载方式拼接和结尾分号；粒度已在文件头、设计文档和元数据声明；字段注释完整
- [ ] 主键/唯一键、分区、审计字段、字符集符合第九节
- [ ] `etl_time` 是字段清单最后一行，且为 `DATETIME NULL DEFAULT NULL`；ETL 正常写入时赋值，不增加 `etl_batch_id`
- [ ] 同粒度、源表子集/超集的多报表已复用同一 ADS，未按报表重复建表
- [ ] 合并 ADS 含 `report_code` 且已写入 UNIQUE KEY；各口径按 `report_code` 分支落地
- [ ] 合并 ADS 的中文 COMMENT 冲突按样板报表取值，其他报表展示名走取数 SQL 别名
- [ ] ETL/调度/接口名称可追溯到表
- [ ] 数据字典、血缘、下游依赖同步更新
- [ ] 测试库执行通过，重复跑批幂等

## 十二、与历史技能文件的关系

- `physical-naming.md`：历史供应链 Excel 项目的 `purchase_amt`、`updated_at`、`ods_<源系统>_<源表>` 无后缀规则，**不适用于当前 BI 项目新表**；仅用于旧表迁移参考。当前项目仅 ODS 保留 `_rt/_di/_df` 后缀，但不沿用旧文件的字段名。
- `ddl-standard.md`：类型映射、索引、分区结构可复用；其中旧 `purchase_amt` 等字段名不作为当前项目命名依据；`_df` 仅作为加载后缀，不是旧项目专属。
- `field-dictionary.md` / `field-dictionary.csv`：旧项目字段字典，不可直接生成当前项目 DDL；当前项目新增字段需按本文建立项目字典后再进入 `gen_ddl.py`。
- `sql-result-standard.md`：SQL 结果集列名、ABS/百分比口径仍适用；输出列应能映射到本文的字段名。

## 十三、版本

- v1.0（2026-12-02）：依据技术蓝图 3.2 节建立；补齐 ODS 加载、DIM、模型粒度、ETL/调度/接口、DDL、审计字段、字典/血缘和评审清单。
- v1.1（2026-12-02）：明确 `etl_time` 为字段清单最后一行，给出 `etl_batch_id`/`etl_time` 的标准落位。
- v1.2（2026-12-02）：按用户要求，所有数仓表层名统一增加 `_di/_df` 后缀；`etl_time` 仍固定最后一行；修正 ODS/加载语义和评审清单。
- v1.3（2026-12-02）：增加 ODS schema/table 边界去重规则，消除 `_oms_oms`、`_srm_srm` 等连续重复；完整源 `schema.table` 映射仍写入数据字典。
- v1.4（2026-12-02）：按用户要求删除 `etl_batch_id`，只保留 `etl_time`；`etl_time` 固定最后一行，默认 `NULL`，由 ETL 写入处理时间。
- v1.5（2026-12-10）：按用户要求，DIM/DWD/DWS/ADS 表名和视图名统一去掉 `_di/_df/_rt/_view` 后缀；仅 ODS 保留 `_rt/_di/_df` 刷新策略后缀。TABLE/VIEW 类型由数据库对象类型识别。
- v1.6（2026-12-10）：按用户要求，后续建表及正式环境迁移的表 COMMENT 统一为简洁中文作用说明，示例“供应商维度表”“采购订单明细事实表”“采购供货月度汇总表”“1028 五金供应明细登记表数据集”；粒度、加载方式等改由文件头、设计文档和元数据承载，表注释不带结尾分号。字段 COMMENT 规则不变。
- v1.9（2026-12-14）：新增 7.5 ADS 复用与合并原则——一个数据集一张 ADS，同粒度/源表子集超集/字段并集的多报表共用一张 ADS；字段取并集、专属列留空；新增 `report_code` 来源标识并入 UNIQUE KEY；业务差异按 `report_code` 分支；中文 COMMENT 冲突沿用样板报表取值、其他报表展示名走取数 SQL 别名；沿用已上线表名不改名；附 1028/1029 合并案例。同步 7.2 表 COMMENT 示例与评审清单。
- v1.8（2026-12-14）：新增 8.0 ODS 复用原则——一个源表一张 ODS，不按报表复制；公共 ODS 保留全量字段和数据，报表过滤下沉 DWD/ADS；附 1028/1029 共用案例。
- v1.7（2026-12-10）：新增 7.4 DWD 复用与合并原则——“一个业务对象一张 DWD”，按业务对象+粒度建、不按报表建；能通过关联补列共用就不新建；业务差异（过滤/常量/`now()`/派生）下沉 ADS；共用型 JOIN 用 `LEFT JOIN` + 命中标记不丢行；改造已上线 DWD 须先验证影响并重跑下游对账。附 1028/1029 共用 `dwd_sc_purchase_order_detail` 案例。
- 后续变更在本节追加版本、日期、变更人、影响范围；不覆盖历史结论。
