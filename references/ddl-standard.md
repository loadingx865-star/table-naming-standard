# DDL 建表规约（v1.5，历史项目）

> **当前 BI 项目的表名/字段命名以 `warehouse-development-standard.md` 为准。** 本文件的类型映射、索引和分区结构可复用，但示例中的 `purchase_amt` 等字段名不属于当前项目命名标准；当前项目仅 ODS 表名保留 `_rt/_di/_df` 后缀，DIM/DWD/DWS/ADS 表名和视图名不带后缀。
> 版本以仓库根目录 `VERSION` 为准，变更记录见 `CHANGELOG.md`。
> 适用：MySQL 8.0 为主，StarRocks / Doris 差异在对应位置单列。
> 字段名依据 `physical-naming.md`，字段类型依据 `type-standard.md` 第六节，注释文本取自 `field-dictionary.md` 的说明列。

## 一、建表六要素

任何一张表必须同时具备，缺一不可：

| # | 要素 | 说明 |
|---|---|---|
| 1 | **主键** | 单列或复合；明细表用 `明细行号`(`detail_line_no`) 保唯一 |
| 2 | **中文 COMMENT** | 表级 + 每个字段级，取自字典说明列，不得写"详见文档" |
| 3 | **审计字段** | `created_at`、`updated_at`（均 `DATETIME`，非空） |
| 4 | **分区键** | 明细表按业务日期，汇总表按 `stat_period` |
| 5 | **字符集** | `utf8mb4` / `utf8mb4_general_ci`，禁止 `utf8`（三字节，存不了 emoji 与部分生僻字） |
| 6 | **层与粒度** | 表名体现 `{层}_{域}_{主题}_{粒度}`，`COMMENT` 里重申粒度 |

## 二、类型映射

| 标准类型 | MySQL 8 | StarRocks | 说明 |
|---|---|---|---|
| 文本 | `VARCHAR(n)` | `VARCHAR(n)` | 编码按源系统最长值 ×1.5 预留；超 500 用 `TEXT` |
| 日期 | `DATE` | `DATE` | 不含时刻 |
| 日期时间 | `DATETIME` | `DATETIME` | 明确时区；无时区按本地时间 |
| 数值 | `DECIMAL(18,4)` | `DECIMAL(18,4)` | 金额 `DECIMAL(18,2)`；**禁止 FLOAT/DOUBLE 存金额** |
| 整数 | `BIGINT` / `INT` | `BIGINT` / `INT` | 主键、行号用 `BIGINT` |
| 布尔 | `TINYINT(1)` 存 1/0 | `TINYINT` | Excel 层是 `是/否`，ETL 层转换，库内不存中文 |

常见错误：

- `VARCHAR` 长度按"看起来够用"随手给（`VARCHAR(20)` 存单号，实际 14 位，加前缀就爆）→ 必须按实测最长值 ×1.5
- 用 `INT` 存编码（`GYS001` 存不进去）→ 编码一律 `VARCHAR`
- 用 `DATETIME` 存纯日期（`00:00:00` 占位）→ 纯日期用 `DATE`
- 用 `VARCHAR(10)` 存百分比字符串 `"95.6%"` → 百分比存 `DECIMAL(6,4)` 小数

## 三、字段顺序

固定六段，便于比对与自动生成：

```
1. 主键 / 唯一标识     po_no, detail_line_no
2. 维度               supplier_code, supplier_name, category_l1, base_name
3. 时间               order_date, plan_delivery_date, actual_delivery_date
4. 度量               purchase_qty, uom, unit_price, purchase_amt
5. 状态与标记         po_status, is_urgent, delay_days
6. 备注与审计         remark, created_at, updated_at
```

维度在前、度量在后，是为了让 `SELECT *` 的结果符合业务阅读习惯，也让列式存储的压缩更有效。

## 四、主键、索引、分区

### 4.1 主键

- 明细表：业务键优先（如 `po_no + detail_line_no`）；无天然键时必须补 `detail_line_no`
- 汇总表：维度组合（如 `stat_period + supplier_code + sku_code`）
- **禁止**用自增 `id` 作唯一主键而不建业务唯一索引——业务重复数据仍会进来
- 主键列一律 `NOT NULL`

```sql
PRIMARY KEY (po_no, detail_line_no)
```

### 4.2 索引

| 场景 | 索引 |
|---|---|
| 关联键（`sku_code`、`supplier_code`、`po_no`、`so_no`） | 普通索引，必建 |
| 时间范围过滤（`order_date`、`stat_date`） | 与分区键配合，通常不必单独建 |
| 高基数枚举（`po_status`） | 不建（选择性低，反而拖慢写入） |
| 编码类长字段 | 不建前缀索引（前 8 位往往相同，等于没建） |

### 4.3 分区

```sql
PARTITION BY RANGE (TO_DAYS(order_date)) (
  PARTITION p202611 VALUES LESS THAN (TO_DAYS('2026-12-01')),
  PARTITION p202612 VALUES LESS THAN (TO_DAYS('2027-01-01'))
);
```

- 明细表按月分区，保留 24 个月
- 汇总表按 `stat_period` 分区（字符串分区需先转日期列）
- StarRocks 用 `PARTITION BY RANGE(order_date)()` 动态分区，并显式指定分桶键 `DISTRIBUTED BY HASH(sku_code) BUCKETS 8`
- **分区键必须在主键内**（MySQL 硬约束），否则建表直接失败

## 五、枚举落地策略

| 情形 | 做法 |
|---|---|
| ≤5 个固定值且极少变（是否、关闭状态） | `TINYINT` + `COMMENT` 写明 1/0 含义 |
| 5~20 个值、可能新增（订单类型、预警等级） | `VARCHAR(20)` + 独立维表，字段只存编码 |
| 开放枚举（不良原因、责任判定） | `VARCHAR(50)` + 维表，新增值先入库再引用 |

**禁止**在业务表里存中文枚举原文（`预警等级 = '黄色预警'`）——改名要全表刷数据，且无法多语言。字典里的中文枚举用于 Excel 层，物理层存编码，维表负责翻译。

## 六、DDL 示例

### 6.1 DWD 明细表

```sql
CREATE TABLE dwd_pur_purchase_order_detail_df (
  po_no              VARCHAR(32)   NOT NULL              COMMENT '采购单号，源系统原样',
  detail_line_no     BIGINT        NOT NULL              COMMENT '明细行号，从1开始连续编号',
  supplier_code      VARCHAR(32)   NOT NULL              COMMENT '供应商编码',
  supplier_name      VARCHAR(128)  NOT NULL              COMMENT '供应商名称，公司全称',
  base_name          VARCHAR(64)               COMMENT '生产基地，仅存基地名',
  category_l1        VARCHAR(32)               COMMENT '商品分类，一级品类',
  sku_code           VARCHAR(64)   NOT NULL              COMMENT 'SKU编码，以主数据为准',
  order_date         DATE                      COMMENT '下单日期',
  plan_delivery_date DATE                      COMMENT '计划交货日期',
  actual_delivery_date DATE                    COMMENT '实际交付日期',
  qty                DECIMAL(18,3)             COMMENT '数量，单位见 uom',
  uom                VARCHAR(16)               COMMENT '主计量单位',
  unit_price         DECIMAL(18,4)             COMMENT '单价(元)',
  purchase_amt       DECIMAL(18,2)             COMMENT '采购金额(元)',
  delay_days         INT                       COMMENT '延期天数，正=逾期 负=提前 0=准时',
  is_urgent          TINYINT(1)    NOT NULL DEFAULT 0 COMMENT '是否加急：1是 0否',
  remark             VARCHAR(500)              COMMENT '备注，每表至多一个',
  created_at         DATETIME      NOT NULL    COMMENT '创建时间',
  updated_at         DATETIME      NOT NULL    COMMENT '数据更新时间',
  PRIMARY KEY (po_no, detail_line_no),
  KEY idx_supplier (supplier_code),
  KEY idx_sku (sku_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单明细宽表（粒度：单号+行号）';
```

### 6.2 DWS 月度汇总表

```sql
CREATE TABLE dws_pur_supplier_delivery_1m (
  stat_period        CHAR(7)       NOT NULL              COMMENT '统计期间 yyyy-mm',
  supplier_code      VARCHAR(32)   NOT NULL              COMMENT '供应商编码',
  supplier_name      VARCHAR(128)  NOT NULL              COMMENT '供应商名称',
  order_po_cnt       BIGINT                 COMMENT '下单单数(笔)',
  purchase_amt       DECIMAL(18,2)          COMMENT '采购金额(元)',
  delay_po_cnt       BIGINT                 COMMENT '延期单数',
  plan_otd_rate      DECIMAL(6,4)           COMMENT '计划交期及时交付率(%)，存小数 0.9560=95.6%',
  avg_delay_days     DECIMAL(8,2)           COMMENT '平均延期天数',
  created_at         DATETIME      NOT NULL COMMENT '创建时间',
  updated_at         DATETIME      NOT NULL COMMENT '数据更新时间',
  PRIMARY KEY (stat_period, supplier_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商交付月度汇总（粒度：期间+供应商）';
```

> `stat_period` 用 `CHAR(7)` 而不是 `DATE`：它是"账期"不是"日期"，`2026-11` 存 `DATE` 会被补成 `2026-11-01`，反而丢失语义。这是字典把 `统计期间` 定为文本的原因。

### 6.3 ADS 报表层

ADS 表对齐报表列，允许冗余与宽表，但字段名仍须合规：

```sql
CREATE TABLE ads_pur_order_otd_1m (
  stat_period            CHAR(7)      NOT NULL COMMENT '统计期间 yyyy-mm',
  region_name            VARCHAR(32)           COMMENT '区域',
  plan_otd_rate          DECIMAL(6,4)         COMMENT '计划交期及时交付率(%)，小数',
  plan_otd_rate_mom_pp   DECIMAL(6,2)         COMMENT '计划交期及时交付率环比变动(pp)',
  plan_otd_rate_yoy_pp   DECIMAL(6,2)         COMMENT '计划交期及时交付率同比变动(pp)',
  updated_at             DATETIME     NOT NULL COMMENT '数据更新时间',
  PRIMARY KEY (stat_period, region_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='区域准交率月报（粒度：期间+区域）';
```

`_pp` 字段存百分点差值（`-1.20` 表示下降 1.2pp），**不除以 100**；`_rate` 存小数。两者不可混用。

## 七、禁止事项

1. 禁止无 `COMMENT` 的表和字段
2. 禁止 `FLOAT`/`DOUBLE` 存金额、单价
3. 禁止中文表名、中文物理字段名
4. 禁止用 `status`、`type`、`name` 这类无主体裸名（必须带业务主体：`po_status`）
5. 禁止把单位写进字段名（`amt_yuan`、`qty_pcs`）
6. 禁止报表层反写明细层（ADS 不得被 DWD 依赖）
7. 禁止在库内保留跨表视图代替 ETL（口径不可控、无法回溯）
8. 禁止手工改生产表结构——DDL 必须走版本化脚本

## 八、上线前检查清单

1. 表名符合 `{层}_{域}_{主题}_{粒度}`，粒度写进 `COMMENT`
2. 主键存在、非空，且分区键在主键内
3. 每个字段有中文 `COMMENT`，与 `field-dictionary.md` 说明一致
4. 类型与字典类型一致（`check_table.py` 的单表结论 + 本文件第二节）
5. 金额 `DECIMAL(18,2)`、单价 `DECIMAL(18,4)`、比率 `DECIMAL(6,4)`
6. 编码字段 `VARCHAR`，长度按实测最长值 ×1.5
7. 关联键已建索引
8. 布尔字段 `TINYINT(1) NOT NULL DEFAULT 0`，无空值
9. `created_at` / `updated_at` 非空且有默认值
10. 字符集 `utf8mb4`
11. DDL 脚本已入版本库，含 `IF NOT EXISTS` 与回滚脚本
