# 物理名规范（v1.5，历史项目）

> **当前 BI 项目请先读 `warehouse-development-standard.md`。** 本文件中的 `purchase_amt`、`updated_at`、`ods_<源系统>_<源表>` 无后缀写法属于历史供应链 Excel 迁移标准，不再作为当前项目新建表的命名依据；当前项目仅 ODS 表名保留 `_rt/_di/_df` 后缀，DIM/DWD/DWS/ADS 表名和视图名不带后缀。
> 版本以仓库根目录 `VERSION` 为准，变更记录见 `CHANGELOG.md`。
> 本文件解决一件事：**Excel 层用中文标准名，数仓层用英文物理名，两者必须一一对应**。
> 中文标准名以 `field-dictionary.md` 为唯一真值；本文件只规定它对应的英文名，不新增业务概念。

## 一、为什么需要双名制

`SKILL.md` 第 2 节要求「简体中文命名，不使用英文」，这是**业务表层**的规则——面向业务人员看表、填表。
但数仓物理层必须有英文名：数据库标识符对中文支持差、BI/调度工具兼容性差、跨库迁移成本高。

两者不冲突，因为它们是同一字段的两张皮：

```
业务表层（Excel / 报表列头）      数仓物理层（DDL / 字段名）
采购金额(元)          ←一一对应→        purchase_amt
        ↑                                    ↑
   字典标准名（唯一真值）              本文件的物理名（唯一真值）
```

**规则**：
1. 一个中文标准名对应且只对应一个英文物理名，反之亦然。
2. 改名必须成对改，并同步 `field-dictionary.md` 与本文件。
3. 中文名承载业务含义，英文名承载技术约束（类型、单位、口径由中文名和字段类型表达，英文名不重复编码单位）。
4. **不允许**出现"只有英文名、没有中文名"的字段——中文名缺失说明业务含义未定义，走 `SKILL.md` 第 6 节新增流程。

## 二、分层与表名

| 层 | 职责 | 命名 | 示例 |
|---|---|---|---|
| ODS | 贴源，保留源系统结构 | `ods_{源系统}_{源表}` | `ods_srm_purchase_order` |
| DWD | 明细清洗、标准化、口径统一 | `dwd_{域}_{主题}_{粒度}` | `dwd_pur_purchase_order_detail_df` |
| DWS | 主题汇总 | `dws_{域}_{主题}_{粒度}` | `dws_pur_supplier_delivery_1m` |
| ADS | 应用/报表层，对齐报表列 | `ads_{域}_{报表主题}_{粒度}` | `ads_pur_order_otd_1m` |

- **域**：`pur` 采购、`sal` 销售、`inv` 库存、`prd` 生产、`org` 组织、`mdm` 主数据
- **粒度**：`_df` 全量快照、`_1d` 日、`_1m` 月、`_1y` 年
- 表名全小写，单词用下划线，不含中文、不含驼峰、不含连字符
- 分区表在表名末尾不加 `_p`，分区信息放 DDL 的 `PARTITION BY`

> ODS 层允许沿用源表名（如 `srm_purchase_order`），但字段仍须有中文 `COMMENT`；从 DWD 起必须使用本文件的物理名。

## 三、字段命名

### 3.1 基本形式

`{业务词}_{修饰}_{后缀}`，全小写下划线。后缀承担类型语义，必须与字段类型的六种定义对齐：

| 中文语义 | 后缀 | 对应类型 | 示例 |
|---|---|---|---|
| 编码 | `_code` | 文本 | `supplier_code` |
| 单号 | `_no` | 文本 | `po_no` |
| 名称 | `_name` | 文本 | `supplier_name` |
| 日期（只到日） | `_date` | 日期 | `plan_delivery_date` |
| 时间点（到秒） | `_at` | 日期时间 | `updated_at` |
| 数量 | `_qty` | 数值 | `purchase_qty` |
| 面积 | `_area_sqm` | 数值 | `purchase_area_sqm` |
| 金额 | `_amt` | 数值 | `purchase_amt` |
| 单价/均价 | `_price` | 数值 | `unit_price` |
| 比率/占比/率 | `_rate` | 数值（小数） | `plan_otd_rate` |
| 天数 | `_days` | 整数/数值 | `delay_days` |
| 时长（小时） | `_hours` | 数值 | `avg_quote_hours` |
| 笔数（单数） | `_po_cnt` | 整数 | `order_po_cnt` |
| 实体计数 | `_cnt` | 整数 | `order_cnt` |
| 排名 | `_rank` | 整数 | `defect_reason_rank` |
| 布尔标记 | `is_` 前缀 | 布尔 | `is_urgent` |
| 枚举/分类 | `_type` / `_level` / `_l1`、`_l2` | 文本 | `order_type`、`category_l1` |
| 备注 | `remark` | 文本 | 每表至多一个 |

### 3.2 硬性禁止

- 禁止驼峰、连字符、空格、中文、拼音（`caiGouJinE`、`采购金额`、`caigou_amt` 均不合规）
- 禁止无意义后缀：`_flag1`、`_col2`、`_tmp`、`_new`、`_old`、`_bak`、`_copy`、`_test`
- 禁止用数字表达口径（`full_storage_time1` 这类），口径必须进名字（`full_storage_at` / `revised_full_storage_at`）
- 禁止把单位写进名字（`amt_yuan`、`qty_pcs`）——单位由中文名与元数据表达；面积例外，用 `_area_sqm` 明确平方米
- 禁止用保留字做字段名：`order`、`group`、`desc`、`key`、`index`、`status`（`status` 必须带主体，如 `po_status`）
- 禁止同一含义两个名字（`supplier_name` / `vendor_name` 并存），也禁止一个名字两种含义（`process_date` 曾同时指 5 种日期）

### 3.3 缩写白名单

只允许以下缩写，其余一律写全：

| 缩写 | 全称 | 说明 |
|---|---|---|
| `sku` | stock keeping unit | 行业通用 |
| `po` | purchase order | 仅用于 `po_no` / `_po_cnt` |
| `so` | sales order | 仅用于 `so_no` |
| `pr` | purchase request | 仅用于 `pr_no` |
| `qty` | quantity | |
| `amt` | amount | |
| `uom` | unit of measure | 主计量单位 |
| `otd` | on-time delivery | 及时交付率 `_otd_rate` |
| `mom` | month over month | 环比 |
| `yoy` | year over year | 同比 |
| `l1` / `l2` | level 1 / 2 | 仅用于分类层级 |

## 四、中英对照表

> 覆盖 `field-dictionary.md` 的基础字段与常用指标。字典新增字段时，本表必须同步补行。
> 「派生」标记表示按规则生成，不单独登记。

### 4.1 单据与编码

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 采购单号 | `po_no` | 文本 |
| 销售订单号 | `so_no` | 文本 |
| 销售合同号 | `sales_contract_no` | 文本 |
| 申请单号 | `pr_no` | 文本 |
| 入库单号 | `inbound_no` | 文本 |
| SKU编码 | `sku_code` | 文本 |
| 供应商编码 | `supplier_code` | 文本 |
| 工件编码 | `part_code` | 文本 |
| 明细行号 | `detail_line_no` | 整数 |

### 4.2 往来主体

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 供应商名称 | `supplier_name` | 文本 |
| 供应层级 | `supply_level` | 文本 |
| 供应商等级 | `supplier_level` | 文本 |
| 专卖店名称 | `store_name` | 文本 |
| 经销商名称 | `distributor_name` | 文本 |
| 采购组织 | `purchase_org` | 文本 |
| 申请工厂 | `apply_factory` | 文本 |
| 收货人 | `receiver_name` | 文本 |
| 收货地址 | `delivery_address` | 文本 |
| 联系电话 | `contact_phone` | 文本 |
| 拆单人 | `split_order_by` | 文本 |
| 创建人 | `created_by` | 文本 |
| 审批人 | `approved_by` | 文本 |

### 4.3 组织与品类维度

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 生产基地 | `base_name` | 文本 |
| 区域 | `region_name` | 文本 |
| 商品分类 | `category_l1` | 文本 |
| 品类 | `category_l2` | 文本 |
| 产品名称 | `product_name` | 文本 |
| 门型 | `door_model` | 文本 |
| 计料分类 | `material_class` | 文本 |
| 芯材 | `core_material` | 文本 |
| 环保等级 | `env_grade` | 文本 |
| 规格型号 | `spec_model` | 文本 |
| 花色 | `color_name` | 文本 |
| SKU名称 | `sku_name` | 文本 |
| 工件名称 | `part_name` | 文本 |
| 采购渠道 | `purchase_channel` | 文本 |
| 订单来源 | `order_source` | 文本 |
| 下单渠道 | `order_channel` | 文本 |
| 责任部门 | `dept_name` | 文本 |
| 不良原因 | `defect_reason` | 文本 |
| 责任判定 | `liability` | 文本 |

### 4.4 日期与时间

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 下单日期 | `order_date` | 日期 |
| 计划交货日期 | `plan_delivery_date` | 日期 |
| 预计完工日期 | `plan_finish_date` | 日期 |
| 修正交货日期 | `revised_delivery_date` | 日期 |
| 实际交付日期 | `actual_delivery_date` | 日期 |
| 入库日期 | `inbound_date` | 日期 |
| 第1次送货日期 / 第2次 / 第3次 | `delivery_date_1` / `_2` / `_3` | 日期 |
| 全部发货日期 | `full_delivery_date` | 日期 |
| 计划审核日期 | `plan_approve_date` | 日期 |
| 计划入库日期 | `plan_inbound_date` | 日期 |
| 创建时间 | `created_at` | 日期时间 |
| 审批日期 | `approve_date` | 日期 |
| 审批时间 | `approve_at` | 日期时间 |
| 数据更新时间 | `updated_at` | 日期时间 |
| 统计期间 | `stat_period` | 文本 |
| 统计日期 | `stat_date` | 日期 |

> `第N次送货日期` 是唯一允许的数字后缀场景：它表达**事件次序**，不是口径。其余数字后缀一律禁止。

### 4.5 数量与金额

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 数量 | `qty` | 数值 |
| 主计量单位 | `uom` | 文本 |
| 平方数 | `area_sqm` | 数值 |
| 下单数量 | `order_qty` | 数值 |
| 采购数量 | `purchase_qty` | 数值 |
| 下单平方数 | `order_area_sqm` | 数值 |
| 采购平方数 | `purchase_area_sqm` | 数值 |
| 第1次送货数量 / 第2次 / 第3次 | `delivery_qty_1` / `_2` / `_3` | 数值 |
| 单价(元) | `unit_price` | 数值 |
| 基准单价(元) | `base_unit_price` | 数值 |
| 月度加权均价(元) | `monthly_weighted_price` | 数值 |
| 采购金额(元) | `purchase_amt` | 数值 |
| 下单金额(元) | `order_amt` | 数值 |
| 交付金额(元) | `delivery_amt` | 数值 |
| 对账金额(元) | `reconcile_amt` | 数值 |
| 应付金额(元) | `payable_amt` | 数值 |
| 应付余额(元) | `payable_balance_amt` | 数值 |
| 开票金额(元) | `invoice_amt` | 数值 |
| 已付款金额(元) | `paid_amt` | 数值 |
| 原价金额(元) | `original_amt` | 数值 |
| 折后金额(元) | `discounted_amt` | 数值 |
| 一级应收金额(元) | `receivable_l1_amt` | 数值 |
| 二级应收金额(元) | `receivable_l2_amt` | 数值 |
| 质量赔款金额(元) | `quality_compensation_amt` | 数值 |
| 计价方式 | `pricing_method` | 文本 |
| 计价量 | `pricing_qty` | 数值 |
| 实际收货数量 | `actual_received_qty` | 数值 |
| 累计剩余可发数量 | `remain_shippable_qty` | 数值 |
| 在制数量 | `wip_qty` | 数值 |
| 已完工未发货数量 | `finished_not_shipped_qty` | 数值 |

> **累计口径**：`累计 + 基础金额` → `cum_{基础物理名}`，如 `累计采购金额(元)` → `cum_purchase_amt`。

### 4.6 状态与标记

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 订单类型 | `order_type` | 文本 |
| 采购订单状态 | `po_status` | 文本 |
| 订单关闭状态 | `close_status` | 文本 |
| 改补类型 | `amend_type` | 文本 |
| 是否主单 | `is_master` | 布尔 |
| 是否独立发货 | `is_independent_delivery` | 布尔 |
| 是否加急 | `is_urgent` | 布尔 |
| 是否价格异常 | `is_price_abnormal` | 布尔 |
| 延期天数 | `delay_days` | 整数 |
| 异常类型 | `exception_type` | 文本 |
| 预警等级 | `warning_level` | 文本 |
| 处理状态 | `handle_status` | 文本 |
| 趋势判定 | `trend` | 文本 |
| 备注 | `remark` | 文本 |

### 4.7 指标字段

| 中文标准名 | 物理名 | 类型 |
|---|---|---|
| 订单数 | `order_cnt` | 整数 |
| 子订单数 | `sub_order_cnt` | 整数 |
| 下单单数(笔) | `order_po_cnt` | 整数 |
| 采购单数(笔) | `purchase_po_cnt` | 整数 |
| 延期单数 | `delay_po_cnt` | 整数 |
| 延期数量 | `delay_qty` | 数值 |
| 延期率(%) | `delay_rate` | 数值 |
| 平均延期天数 | `avg_delay_days` | 数值 |
| 计划交期剩余天数 | `plan_remain_days` | 整数 |
| 修正交期剩余天数 | `revised_remain_days` | 整数 |
| 计划交期及时交付率(%) | `plan_otd_rate` | 数值 |
| 修正交期及时交付率(%) | `revised_otd_rate` | 数值 |
| 上年同月均价(元) | `last_year_month_price` | 数值 |
| 同SKU最低均价(元) | `sku_min_price` | 数值 |
| 均价同比变动幅度(%) | `price_yoy_change_rate` | 数值 |
| 均价环比(%) | `price_mom_rate` | 数值 |
| 价格差异比例(%) | `price_diff_rate` | 数值 |
| 平均约定交期(天) | `avg_agreed_lead_days` | 数值 |
| 平均实际交付周期(天) | `avg_actual_cycle_days` | 数值 |
| 平均报价时长(小时) | `avg_quote_hours` | 数值 |
| 齐套订单数 | `kit_order_cnt` | 整数 |
| 齐套完成数 | `kit_completed_cnt` | 整数 |
| 齐套交付率(%) | `kit_delivery_rate` | 数值 |
| 售后率(%) | `after_sales_rate` | 数值 |
| 改补单数 | `amend_order_cnt` | 整数 |
| 有效责任改补单数 | `valid_liability_amend_cnt` | 整数 |
| 有效责任单据数 | `valid_liability_doc_cnt` | 整数 |
| 不良原因占比(%) | `defect_reason_rate` | 数值 |
| 不良原因排名 | `defect_reason_rank` | 整数 |
| 接单数量 | `received_qty` | 数值 |
| 完工数量 | `finished_qty` | 数值 |
| 发货数量 | `shipped_qty` | 数值 |
| 产能数量 | `capacity_qty` | 数值 |
| 负荷率(%) | `load_rate` | 数值 |
| 产能缺口 | `capacity_gap` | 数值 |
| 连续超产能期数 | `over_capacity_periods` | 整数 |
| 急单量 | `urgent_qty` | 数值 |
| 急单比例(%) | `urgent_rate` | 数值 |
| SKU活跃度排名 | `sku_activity_rank` | 整数 |
| 交付额占采购额比例(%) | `delivery_to_purchase_rate` | 数值 |
| 对账额占交付额比例(%) | `reconcile_to_delivery_rate` | 数值 |
| 应付额占对账额比例(%) | `payable_to_reconcile_rate` | 数值 |
| 交付额占下单额比例(%) | `delivery_to_order_rate` | 数值 |

**派生规则（不单独登记）**：

| 中文模式 | 物理名模式 | 示例 |
|---|---|---|
| `[指标]环比(%)` | `{指标物理名}_mom_rate` | `order_cnt_mom_rate` |
| `[指标]同比(%)` | `{指标物理名}_yoy_rate` | `order_cnt_yoy_rate` |
| `[指标]环比变动(pp)` | `{指标物理名}_mom_pp` | `load_rate_mom_pp` |
| `[指标]同比变动(pp)` | `{指标物理名}_yoy_pp` | `load_rate_yoy_pp` |
| `[指标]同比变动幅度(%)` | `{指标物理名}_yoy_change_rate` | `price_yoy_change_rate` |

## 五、与 Excel 层的转换约定

| 场景 | 做法 |
|---|---|
| Excel 导 Excel | 用中文标准名，不出现物理名 |
| Excel 入库 / 建 DDL | 中文名 → 物理名，按第四节查表；查不到则走新增流程，不得直译 |
| 报表 SQL 输出列 | 建议用物理名（见 `sql-result-standard.md`），前端再映射为中文列头 |
| BI 语义层 | 中文标准名作展示名，物理名作字段引用，两侧自动对应 |

**直译是禁止的**：`采购金额(元)` 不能直译成 `purchase_amount_yuan`（单位进了名字）或 `cgje`（拼音缩写）。必须查表得到 `purchase_amt`。

## 六、自查清单

建表或改表前逐条确认：

1. 每个字段都能在第四节查到物理名，或在 `SKILL.md` 第 6 节完成新增登记
2. 物理名与中文名一一对应，无一对多、多对一
3. 后缀与类型匹配（`_date`↔日期、`_at`↔日期时间、`_amt`↔金额…）
4. 无驼峰、无拼音、无连字符、无数字后缀（`第N次` 事件序列除外）
5. 无保留字裸用（`status` → `po_status`）
6. 布尔字段统一 `is_` 前缀
7. 比率字段统一 `_rate` 且存小数（不是 `_pct`、不存百分点）
8. 表名符合 `{层}_{域}_{主题}_{粒度}`，且与 DDL 的 `COMMENT` 一致
9. 新增/改名已同步 `field-dictionary.md`、本文件与 `VERSION`

## 七、与源码现状的差距

对 `源代码` 目录 49 个 SQL 的实测（详见 `_技能问题分析与优化方案.md` 第三节）：

| 现状 | 违反条款 |
|---|---|
| 别名混用驼峰、下划线、单引号（`orderNo` / `order_number` / `'contractCount'`） | 3.2 |
| 数字后缀表达口径（`fullStorageTime1`、`psnName1`、`dic_name2`） | 3.2 |
| 拼写错误固化（`spitBase` 应为 `split`） | 3.2 |
| 同一字段多种写法（`ooi.order_number` → 3 种别名） | 3.2 |
| 同一别名多种含义（`process_date` 指 5 种日期） | 3.2 |
| `ABS()` 抹掉时间方向 | 见 `sql-result-standard.md` |

本文件是源码改造的目标态；迁移步骤见 `sql-result-standard.md` 第五节。
