# SQL 结果集规范（v1.5）

> 版本以仓库根目录 `VERSION` 为准，变更记录见 `CHANGELOG.md`。
> 适用对象：`源代码` 目录下所有报表 SQL（当前 19 个报表目录 / 49 个文件）。
> 定位：SQL 结果集的列名就是下游 Excel/报表的列头，是"Excel 规范"与"数仓规范"的衔接点。这里定了，两头才连得上。

## 一、为什么单独管 SQL

Excel 层的字段名、类型都能校验，但数据是从 SQL 出来的。SQL 侧的三个问题会绕过所有 Excel 校验：

1. **列名不稳**：裸列直接输出源字段名，源表一改，报表列头就变，下游模板全崩。
2. **口径失真**：`ABS(DATEDIFF(...))` 把"提前/逾期"抹成"相差几天"，指标方向反了也看不出来。
3. **约定被反复污染**：SQL 按百分点输出 `92`，导成 Excel 就违反"`(%)` 存小数"；下次从 SQL 重新出数，好不容易迁移好的表又被污染回去。

## 二、列名规则

### 2.1 必须显式 `AS`

每个输出列都要有别名，禁止裸列：

```sql
-- 禁止
SELECT spo.purchase_order_code, ps.schedule_confirm_date, spo.base_name FROM ...

-- 允许
SELECT spo.purchase_order_code AS po_no,
       ps.schedule_confirm_date AS plan_approve_date,
       spo.base_name           AS base_name
FROM ...
```

裸列的危害不是"不好看"：`purchase_order_code` 这类源字段名会原样变成报表列头，与中文标准名 `采购单号` 对不上，`check_table.py` 会判"字段名不在字典"。

### 2.2 别名风格二选一，全项目统一

| 风格 | 示例 | 适用 |
|---|---|---|
| **物理名（推荐）** | `purchase_amt` | 结果集直接入库或喂 BI，前端再映射中文列头 |
| 中文标准名 | `采购金额(元)` | 结果集直接出 Excel，无中间层 |

**不允许同一项目内混用**，更不允许驼峰/下划线/引号三种风格并存（源码现状见第六节）。

### 2.3 禁止的别名写法

| 禁止 | 反例（源码实测） | 原因 |
|---|---|---|
| 单引号别名 | `AS 'contractCount'`、`AS 'stageType'`（5 处） | 不是标准标识符，跨库/BI 工具兼容差 |
| 数字顺序后缀 | `fullStorageTime1`、`fullDeliveryCycle1`、`psnName1`/`psnName2`、`dic_name2`~`5`（11 处） | 后缀不表达口径，看名字不知道和第 1 个有什么区别 |
| 拼写错误 | `spitBaseId`、`spitBase`（`split` 误写）、`orderPurDate` | 错误一旦进别名就会被下游继承，改起来要动报表 |
| 驼峰与下划线混用 | `orderNo` / `orderNumber` / `order_number` 三种写法指同一字段 | 同一概念三个名字，关联时必然错 |
| 无主体裸名 | `status`、`type`、`name` | 见 `physical-naming.md` 3.2 |
| 拼音/缩写 | `cgje`、`sl`、`je` | 无人能读懂，且与中文标准名无对应关系 |

## 三、口径规则（比命名更容易出错）

### 3.1 时间差禁止 `ABS()`

```sql
-- 禁止：方向丢失
MAX(ABS(DATEDIFF(spo.full_storage_time, spo.full_delivery_time))) AS fullDeliveryCycle
ABS(DATEDIFF(spo.purchase_lead_time, now()))                       AS differDay

-- 允许：保号，别名体现方向
DATEDIFF(spo.full_delivery_time, spo.full_storage_time) AS delivery_delay_days
DATEDIFF(spo.purchase_lead_time, CURDATE())             AS plan_remain_days
```

字典明确规定：`延期天数` 正=逾期、负=提前、0=准时；`计划交期剩余天数` 正=剩余、负=已超期。
`ABS()` 之后这些语义全部消失，且**原始差值不可逆**——事后再想还原"提前还是逾期"，只能重跑全量。

源码实测 7 处 `ABS(DATEDIFF(...))`，分布在订单跟踪表、采购订单列表，全部需要改。

### 3.2 比率必须除零保护 + 存小数

```sql
-- 禁止：无零保护 + 按百分点
(contractNum24 + contractNumLs24 - contractNum23) * 100.0 / contractNum23

-- 允许：零保护 + 小数 + 保留 4 位
ROUND(
  (contract_num_cur + contract_num_supp - contract_num_prev)
  / NULLIF(contract_num_prev, 0), 4
) AS order_cnt_yoy_rate
```

- 分母为 0 时 `NULLIF` 返回 `NULL`，报表显示空而不是除零报错，也不会伪造成 0
- `(%)` 字段存小数（`0.956` = 95.6%），**不要 `*100`**
- `(pp)` 字段存百分点差值（`-1.2`），**不要 `/100`**
- 同比分子里若掺了"补录量"（源码中的 `contractNumLs24`），必须在注释里写明口径，否则读数的人无法判断可比性

### 3.3 禁止把单位拼进字符串

```sql
-- 禁止：数值变成"3天5小时"文本，无法聚合、无法比较
CONCAT(FLOOR(TIMESTAMPDIFF(HOUR, MAX(ooi.submit_date), NOW()) / 24), '天',
       MOD(TIMESTAMPDIFF(HOUR, MAX(ooi.submit_date), NOW()), 24), '小时') AS nodeTimeliness

-- 允许：拆成两个数值列
TIMESTAMPDIFF(HOUR, MAX(ooi.submit_date), NOW()) DIV 24 AS node_elapsed_days,
TIMESTAMPDIFF(HOUR, MAX(ooi.submit_date), NOW()) MOD 24 AS node_elapsed_hours
```

同理禁止 `CONCAT(ROUND(x,2),'%')`——百分比是数值，`%` 只是显示格式，应由前端或 Excel 数字格式负责。

### 3.4 名字必须与内容一致

源码里最典型的一处：

```sql
CONCAT(ROUND(overtime_orders * 100.0 / NULLIF(total_orders, 0), 2), '%') AS 'contractCount'
```

这是**加班超时率**，却被命名为"合同数"（`contractCount`）。它同时违反了三条：数值带 `%`、按百分点存、名称与内容错位。改法：

```sql
ROUND(overtime_orders / NULLIF(total_orders, 0), 4) AS overtime_rate
```

## 四、工程规则

### 4.1 环境 schema 参数化

```sql
-- 禁止：UAT 与生产混写
FROM uat_srm.srm_purchase_order spo        -- 第 22 行
--        <if ...> from srm.srm_purchase_order spo   -- 第 24 行注释块里是 srm
```

```sql
-- 允许：由 MyBatis/调度参数注入
FROM ${schema}.srm_purchase_order spo
```

同一文件里 `uat_srm.` 与 `srm.` 并存，一旦切环境就报错或读错库。源码中至少涉及 4 套库前缀：`uat_srm`、`srm`、`oms_`、`uat_tbb_ipc`、`uat_gushen_bdp_core`。

### 4.2 业务枚举不硬编码

```sql
-- 禁止
AND spo.base_name IN ('橱衣柜基地', '洛舍基地', '整木基地')
AND sssi.supplier_basic_class = 'WJ'
AND ooc.contract_type IN ('10005','10007','10006','10003','10015','10014','10023','10004','10002','10001','10016','100021')
```

```sql
-- 允许：走维表或参数
AND spo.base_name IN (SELECT base_name FROM dim_base WHERE is_active = 1)
AND sssi.supplier_basic_class = #{supplierClass}
```

硬编码的后果：业务新增一个基地/合同类型，要改 SQL 重新发布；`'100021'` 这种 6 位值还疑似录入错误（其余均为 5 位），硬编码后无人能发现。

### 4.3 `delete_flag` 位置必须统一

```sql
-- 语义 A：主表无匹配行也保留（左连接）
LEFT JOIN t ON t.id = m.id AND t.delete_flag = 0

-- 语义 B：退化为内连接，主表无匹配行被过滤
LEFT JOIN t ON t.id = m.id
WHERE t.delete_flag = 0
```

两者结果不同。规范：**从表过滤条件写在 `ON` 里，主表过滤写在 `WHERE` 里**，不得混用。源码中两种写法并存。

### 4.4 副本收敛

源码中同一报表存在多份副本：`销售订单统计表sql1..sql7`、`销售订单统计表-子订单号sql1..sql9`、`计划接单*按大区sql1/sql2`、`在手数据.txt` 与 `在手数据-优化.txt`。

规范：

- 一个报表一个 SQL 文件，副本进 git 分支而不是 `sql2`、`sql3`
- 历史版本若必须保留，文件头标 `-- STATUS: deprecated`
- 文件名不得以 `sql1`、`_优化`、`_最终` 结尾

## 五、文件头注释（强制）

```sql
-- ============================================================
-- 报表名称：五金供应明细登记表
-- 业务域：采购（pur）        层：ADS
-- 粒度：采购单号 + 明细行号
-- 口径说明：仅统计 order_status='APPROVED' 且 master_flag='N' 的采购单，
--           base_name 限定三大基地，供应商限定五金类（supplier_basic_class='WJ'）
-- 关联键：po_no / supplier_code / sku_code（注意：预警表 SKU 编码体系不同，需对照表）
-- 输出列：见文件末尾「列说明」或 references/physical-naming.md
-- 负责人：待填        版本：v1        最后变更：2026-11-23
-- ============================================================
```

没有这段注释的 SQL 不允许上线——半年后没人能说清 `master_flag='N'` 是过滤掉了什么。

## 六、源码现状对照（49 文件实测）

| 问题 | 实测数量 | 违反条款 | 处理 |
|---|---|---|---|
| 同源字段多别名 | 14 组 | 2.3 | 选唯一名 |
| 同别名多源字段 | 15 组 | 2.3 | 拆名（`process_date` 拆成 5 个） |
| `ABS(DATEDIFF)` | 7 处 | 3.1 | 保号 + 改别名 |
| `*100.0` 无 `NULLIF` | 12 处 | 3.2 | 去 `*100`、加 `NULLIF`、`ROUND(...,4)` |
| 单位拼进字符串 | 2 处 | 3.3 | 拆数值列 |
| 单引号别名 | 5 处 | 2.3 | 改标准标识符 |
| 数字后缀别名 | 11 处 | 2.3 | 按口径重命名 |
| 裸列（无 AS） | 大量 | 2.1 | 补别名 |
| UAT/生产 schema 混用 | 4 套前缀 | 4.1 | 参数化 |
| 硬编码业务枚举 | 3 类 | 4.2 | 维表或参数 |
| 多副本 | 4 组 | 4.4 | 收敛到单文件 + git |

`process_date` 是最严重的一例，一个别名对应 5 个源字段：

```sql
ooi.complex_date        AS process_date
ooi.drawing_date        AS process_date
ooi.split_complex_date  AS process_date
ooi.split_order_date    AS process_date
osoi.plan_approve_date  AS process_date
```

拆名方向：`drawing_date` → `drawing_date`（审图日期）、`split_order_date` → `split_order_date`（拆单日期）、`split_complex_date` → `split_complex_date`（拆单审核日期）、`complex_date` → `quote_date`（报价日期）、`plan_approve_date` → `plan_approve_date`（计划审核日期）。

## 七、迁移步骤

1. **导出清单**：解析每个文件的 `SELECT` 列表，产出「源字段 → 现别名 → 标准字段名 → 物理名」四列。可脚本半自动完成。
2. **归一命名**：14 组同义异名选唯一名；15 组同名异义拆名；按下表优先级取名——字典已有标准名 > 物理名规则 > 新增字段流程。
3. **修口径**：`ABS` 保号、`*100` 去掉、补 `NULLIF`、单位拆列。**这一步会改变指标数值**。
4. **回归比对**：改前改后各跑一次，比对行数与关键指标汇总值。符号方向修正后 `延期天数` 的合计会变，属预期；若行数变了，说明 `delete_flag` 或 JOIN 被改动，必须查清。
5. **收敛副本**：保留一份，其余标 `deprecated` 或删除。
6. **补注释**：按第五节模板补齐文件头。
7. **固化**：提交前跑 `check_table.py`（导出的结果集）+ `check_cross.py`（多表一致性）。

## 八、检查清单

1. 每个输出列都有 `AS`，无裸列
2. 别名风格全项目统一（物理名 或 中文标准名，二选一）
3. 无单引号别名、无数字后缀（`第N次` 事件序列除外）、无拼写错误
4. 同一源字段只有一个别名，同一别名只对应一个源字段
5. 时间差无 `ABS()`，别名体现方向（`_delay_days` / `_remain_days`）
6. 比率有 `NULLIF` 保护、存小数、`ROUND(...,4)`，无 `*100`、无 `%` 拼接
7. 数值不拼单位字符串
8. schema 用参数，无 `uat_` 硬编码
9. 业务枚举走维表或参数，无 `IN ('编码'...)` 硬编码
10. `delete_flag` 按 4.3 的位置约定
11. 文件头注释完整（报表名/域/层/粒度/口径/关联键/负责人/版本）
12. 无 `sql2`、`_优化`、`_最终` 类副本
