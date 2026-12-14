# 变更记录（CHANGELOG）

> 版本号单一来源：仓库根目录 `VERSION` 文件。`SKILL.md`、`references/*.md` 标题里的版本号只是镜像，实际以 `VERSION` 为准。
> 格式参考 Keep a Changelog；日期为变更生效日。

## [1.8.9] - 2026-12-14

### 变更（按用户最新要求）

- 新增 **ADS 复用与合并原则**：“一个数据集一张 ADS”，同粒度、源表成子集/超集、字段成并集关系的多张报表共用一张 ADS，不按报表各建一张。
- 字段取并集、报表专属列在其他报表行置 NULL；新增 `report_code` 来源标识列并写入 UNIQUE KEY；各报表业务差异按 `report_code` 分支落地 ADS 装载。
- **中文 COMMENT 冲突处理（用户拍板）**：合并后一个物理字段只有一个中文备注，冲突时沿用样板报表（先建/已上线）的 Excel 字段名，其他报表展示名在该报表取数 SQL 用 `AS` 别名逐字对齐，不改物理备注。
- 合并沿用已上线表名，不新建、不 `ALTER TABLE RENAME`；表 COMMENT 扩展为覆盖多报表的简洁作用说明。
- 1028 五金供应明细与 1029 外协五金供应明细合并为一张 `ads_sc_hardware_supply_detail_report`（沿用 1028 名），三处中文名冲突取 1028 叫法（销售/客户单号、合计、下单备注）。
- `warehouse-development-standard.md` 升至 v1.9（新增 7.5 节，同步 7.2 示例与评审清单）。

## [1.8.8] - 2026-12-14

### 变更（按用户最新要求）

- 新增 **ODS 复用原则**：“一个源表一张 ODS”，不按报表复制；公共 ODS 保留全量字段和全部业务数据，报表过滤下沉 DWD/ADS。
- 明确 1028/1029 共用 3 张采购相关 ODS；1028 额外使用的计划排期 ODS 也保持公共表，不为 1029 建副本。
- 明确采购明细 ODS 必须全量贴源，不能使用 1028 早期抽样数据服务 1029。
- `warehouse-development-standard.md` 升至 v1.8（新增 8.0 节）。

## [1.8.7] - 2026-12-10

### 变更（按用户最新要求）

- 新增 **DWD 复用与合并原则**：“一个业务对象一张 DWD”，按业务对象+粒度建、不按报表建；能通过关联补列共用就不新建；业务差异（过滤/常量/`now()`/派生）下沉 ADS；共用型 JOIN 用 `LEFT JOIN` + 命中标记不丢行；改造已上线 DWD 须先验证影响并重跑下游对账。附 1028/1029 共用 `dwd_sc_purchase_order_detail` 案例。
- `warehouse-development-standard.md` 升至 v1.7（新增 7.4 节）；项目内 `DIM_DWD分层设计_41表.md` 3.3 同步一条。

## [1.8.6] - 2026-12-10

### 变更（按用户最新要求）

- 后续建表及正式环境迁移的表 COMMENT 统一为简洁中文作用说明，如“供应商维度表”“采购订单明细事实表”“采购供货月度汇总表”“1028 五金供应明细登记表数据集”。
- 表 COMMENT 不拼接粒度、加载方式、对象类型、刷新频率或源表路径，也不带结尾分号；粒度继续写入 SQL 文件头、设计文档和元数据。
- 字段 COMMENT 规则不变，ADS 字段中文备注仍逐字对齐 Excel。
- `warehouse-development-standard.md` 升至 v1.6，并同步评审清单。

## [1.8.5] - 2026-12-10

### 变更（按用户最新要求）

- DIM/DWD/DWS/ADS 表名和视图名统一去掉 `_di/_df/_rt/_view` 后缀；TABLE/VIEW 类型由数据库对象类型识别。
- 仅 ODS 保留 `_rt/_di/_df` 刷新策略后缀。
- `warehouse-development-standard.md` 升至 v1.5；`SKILL.md` 与相关当前项目说明同步。

## [1.8.4] - 2026-12-02

### 更正

- 按用户要求删除 `etl_batch_id`，建表语句只保留 `etl_time` 一个处理时间字段。
- `etl_time` 固定为字段清单最后一行，定义为 `DATETIME NULL DEFAULT NULL COMMENT 'ETL处理时间'`；由 ETL 写入实际处理时间，默认空，字段不可省略。
- 大数据量按 `etl_time` 时间区分每次加载，不再设计批次标识字段。
- `warehouse-development-standard.md` 升至 v1.4；`SKILL.md` 同步。
- `self_check.py` 升至 v1.8.4：源码回归跳过 `.workbuddy` 与 `工作脚本归档`，避免新增备份/脚本导致假失败。

## [1.8.3] - 2026-12-02

### 澄清

- ODS 命名增加 **schema/table 边界去重**：
  - `tbb_oms` + `oms_order_info` → `ods_sie_tbb_oms_order_info_di`
  - `srm` + `srm_purchase_order` → `ods_scm_srm_purchase_order_di`
  - 保留 schema 完整名，只删除表名开头与 schema 末尾重复的 token。
- 去重仅处理边界，不删除表名内部业务词；去重后为空则保留原表名。
- 目标表名与实际源 `schema.table` 的完整映射必须写入数据字典，避免去重后失去可追溯性。
- `warehouse-development-standard.md` 升至 v1.3；`SKILL.md` 入口同步。

## [1.8.2] - 2026-12-02

### 变更（按用户最新要求）

- 当前项目所有数仓表名统一增加 `_di` / `_df` 后缀，覆盖 ODS、DIM、DWD、DWS、ADS：
  - ODS：`ods_<source_system>_<schema_name>_<table_name>_<di|df>`
  - DIM：`dim_<dimension_object>_<di|df>`
  - DWD：`dwd_<business_object>_<data_desc>_<grain_or_type>_<di|df>`
  - DWS：`dws_<business_subject>_<data_desc>_<time_grain>_summary_<di|df>`
  - ADS：`ads_<business_subject>_<data_desc>_<purpose>_<di|df>`
- `_di` 对应增量加载，`_df` 对应全量加载；表名后缀必须与 ETL 的 `inc/full` 一致。
- `etl_time` 继续强制为所有物化表字段清单最后一行；`etl_batch_id` 位于其前一行、可选。
- `warehouse-development-standard.md` 升至 v1.2；`SKILL.md`、`physical-naming.md`、`ddl-standard.md` 的“当前项目不加后缀”旧表述同步修正。

### 说明

- 本条更正取代 1.8.1 中“ODS 表名不加 `_di/_df`”的表述，以用户最新要求为准。

## [1.8.1] - 2026-12-02

### 澄清

- 明确当前项目 ODS 表名**不添加** `_di/_df`：`ods_<source_system>_<schema_name>_<table_name>`；加载方式由 ETL 元数据/批次控制，不进入表名。
- 明确 `etl_time` 为所有 ODS/DWD/DWS（以及物化 ADS）的审计字段，**固定为字段清单最后一行**：`DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'ETL处理时间'`；不支持默认值的引擎由 ETL 显式写入。
- `etl_batch_id` 位于 `etl_time` 前一行，可选；`etl_time` 不可省。
- `warehouse-development-standard.md` 升至 v1.1；`SKILL.md` 数仓标准入口同步。

## [1.8.0] - 2026-12-02

依据《德华兔宝宝 BI 系统建设项目-技术蓝图方案设计》3.2 数仓开发实施方案，建立当前项目数仓标准。

### 新增

- **`references/warehouse-development-standard.md`（v1.0）**：
  - 保留文档 3.2 的分层、业务系统、业务主题、ODS/DIM/DWD/DWS/ADS 表名和字段后缀规则；
  - 补齐 ODS 加载方式（本项目 ODS 不使用 `_di/_df` 后缀）、DIM 维度、事实/维度粒度、ETL/调度/接口命名、DDL、审计字段、数据字典/血缘、变更治理和评审清单；
  - 明确 `_rate` 存 0–1、`_pct` 存 0–100、`_amount/_qty` 统一词、日期 `_date`/时间 `_time`；
  - 与旧 `physical-naming.md` / `ddl-standard.md` 的历史项目规则划清边界。

### 变更

- `SKILL.md`：目标增加“数仓标准统一”；数仓路径改为**先读 `warehouse-development-standard.md`**；核心规则第 7 条改为当前项目 `purchase_amount/_time`，不再使用旧 `purchase_amt/_at/_di/_df`。
- `physical-naming.md`、`ddl-standard.md`：顶部加“历史项目”提示，避免当前项目误用旧命名。
- `Resources`：新增当前项目数仓标准入口，并标注旧物理名/DDL 文件的适用范围。
- `VERSION` 升至 **1.8.0**；`warehouse-development-standard.md` v1.0。
- `scripts/self_check.py` 升至 v1.8.0：源码别名回归改为只读取报表 `.txt`，并跳过 `.workbuddy` 备份和后续新增的辅助 `.sql`，避免源码目录变化造成假失败。

### 说明

- 本文档原 Word 的编辑器通道在读取时持续超时，本轮未修改原 docx；规范内容已落到技能参考文件，待编辑器通道恢复后可再回写文档。
- 当前项目字段字典/`gen_ddl.py` 仍绑定旧供应链字段；本项目建表以新标准为准，字段字典迁移需另行确认后执行。

## [1.7.0] - 2026-11-23

上线前加固：修复已复现的漏检与假通过，补持久回归入口和技能自身迭代机制。**真实数据库执行未在本轮验证**，见本节末尾。

### 修复

1. **SQL 子查询漏检（最严重）**
   - 现象：`extract_selects()` 只保留 `depth=0` 的最外层 SELECT。49 个源码文件实际识别 266 个 SELECT，修复前只扫描 53 个，20 个文件受影响；子查询里的 `ABS(DATEDIFF())`、`*100` 不会被发现。
   - 修复：安全/口径规则扫描所有 SELECT 层级；最终输出别名、裸列、通配和 `--dump-aliases` 仍只取最外层，避免别名映射被内部列扩张。
   - 验证：真实源码 ERROR 由 21 增至 33，新增 12 条均为区域同比表/门店同比表的子查询 `%` 拼接；最终输出唯一别名仍为 266 个。

2. **字典 `--check` 无法发现 CSV 陈旧**
   - 现象：篡改 CSV 中的 `purchase_amt` 后 `--check` 仍返回 0；文档承诺的“CSV 与 md 不一致”从未实现。
   - 修复：写文件和 `--check` 共用确定性序列化；检查 CSV 缺失/内容不一致，以及同一中文名多物理名、不同中文字段占用同一物理名。
   - 验证：原 CSV 重新生成后 `--check` 通过；篡改、缺失、冲突分别返回 1/1/2。

3. **DDL 生成器输出非法 SQL 仍返回成功**
   - 现象：非法表名 `bad-table`、重复 `采购单号`、`dec(abc)`、未转义表注释都会生成 DDL 且退出码 0。
   - 修复：表名只允许小写 snake_case；拒绝重复字段/物理名、空物理名、未知修饰符和非法精度；表注释单引号按 SQL 规则转义。
   - 验证：G02a–G02e 全部返回预期退出码，单引号注释输出 `供应商''s表`。

4. **Excel 表头、公式和空表假通过**
   - 现象：表头 `采购单号 ` 被 `strip` 后 0 ERROR/0 WARN；0 数据行表判“通过”；`data_only=True` 看不到跨表公式；非法 `--sample` 没有参数错误。
   - 修复：保留原始表头检查首尾空格/不可见字符/非文本；空表提示“类型与主键未验证”；另读公式视图拦截跨 Sheet/外部工作簿公式；`--sample < 0` 和缺少 openpyxl 返回 2。
   - 验证：T03/T04/T05/T08 通过；1000 行 × 30 列耗时约 2.1 秒。

5. **跨表空列误报与依赖边界**
   - 修复：空列不参与跨表类型冲突；依赖缺失/非法参数返回 2。
   - 验证：C02 空列场景 0 ERROR。

6. **SQL 目录扫描误收技能备份文件**
   - 现象：从项目根目录扫描时会递归读到 `.workbuddy` 下的自检输出，文件数从 49 变 50。
   - 修复：扫描目录自动跳过 `.workbuddy`、`.git`、`__pycache__`、`node_modules`、`.venv`、`venv`、`dist`、`build`。
   - 验证：真实源码恢复为 49 个文件、266 个 SELECT。

### 新增

- **`scripts/self_check.py`** —— 持久回归入口：动态生成测试数据，覆盖 T01–T08、C01–C02、S01–S04、D01–D04、G01–G02，共 28 项；当前 **PASS 28 / FAIL 0**。
- **`SKILL.md` §8“技能自身维护与迭代”** —— 四类变更、新字段申请单、发布命令、试运行与门禁节奏。
- **SKILL.md frontmatter 触发描述** —— 补 SQL 结果集、CREATE TABLE、DDL、ODS/DWD/DWS/ADS、英文物理名、技能自检等触发词。

### 版本与验证

- `VERSION` 升至 **1.7.0**；`check_table.py`、`check_cross.py`、`check_sql.py`、`gen_dict_csv.py`、`gen_ddl.py`、`self_check.py` 均为 1.7.0。
- 真实源码：49 文件，ERROR 33，WARN 570；新增 12 条 ERROR 已逐条核对，全部来自区域同比表/门店同比表的子查询百分比拼接（子查询漏扫原共影响 20 个文件）。
- 字典：148 字段 / 148 物理名；`gen_dict_csv.py --check` 通过。
- **未完成项**：MySQL/StarRocks DDL 仅做文本生成与非法输入回归，未连接真实数据库执行；`.xls`/`.csv` 仍不支持；133 个候选字段仍需业务确认。

## [1.6.0] - 2026-11-23

P2：把源码纳入规范范围，并让字典从「给人看」变成「能驱动工具」。

### 新增

- **`scripts/check_sql.py`**（v1.6.0）—— SQL 结果集校验器，在提交前拦截：`ABS(DATEDIFF)` 抹时间方向、`*100` 按百分点输出、`'%'` 拼字符串、除法无 `NULLIF`、单引号别名、数字后缀别名、裸列、`*` 通配、UAT schema 硬编码、业务枚举硬编码、副本命名、缺文件头注释；跨文件检测同义异名 / 同名异义（同名异义按「列名是否不同」判定，避免同表别名差异造成误报）。
  - 自带 `--dump-aliases` 导出「文件,行号,源字段,别名」CSV，供构建映射表。
  - 实测 49 个源码文件：21 个 ERROR（全为 `ABS` 与 `%` 拼接）、501 个 WARN。
- **`references/alias-mapping.md`**（v1.6）—— 266 个 SQL 别名的全量归一映射：
  - 55 个可直接改名、133 个需新增字段、68 个需改造、10 个为占位/废弃列；
  - 45 个多源别名分三类裁定：4 个语义冲突、25 个兜底表达式、16 个口径差异；
  - 含「归并五步法」与「需改造而非改名」对照表。
- **`scripts/gen_dict_csv.py`**（v1.6.0）+ **`references/field-dictionary.csv`** —— 字典结构化双轨。CSV 由 `field-dictionary.md`（类型/枚举/必填）与 `physical-naming.md`（物理名）合并生成，148 个字段 100% 有物理名；`--check` 可在 CI 中校验覆盖率。md 仍是唯一人工维护源，CSV 不手改。
- **`scripts/gen_ddl.py`**（v1.6.0）—— 按中文字段清单生成 `CREATE TABLE`：自动取物理名、类型、精度、中文 COMMENT、主键、编码索引，支持 `累计*` 与 `*环比/同比*` 派生字段。实测可生成 DWD/DWS/ADS 三层的合法 DDL。

### 变更

- `SKILL.md` 路径选择表由 7 行扩为 9 行（新增「提交 SQL 前」「生成 DDL」）。
- Resources 补 4 个新条目，`physical-naming.md` 对照条数由「110+」校正为「142」。
- 版本口径澄清：references 标题里的版本号是**该文件最后一次实质变更版本**，不再要求与 `VERSION` 同步镜像（避免每次发版都要改 6 个文件标题）。

### 版本治理

- `VERSION` 升至 1.6.0。

## [1.5.0] - 2026-11-23

P1：补齐「数据集成层」与「数仓物理层」，让规范从 Excel 打通到 DDL。

### 新增

- **`scripts/check_cross.py`**（v1.5.0）——跨表一致性校验器，补上 `SKILL.md` 第 3 节标注为最高优先级、但此前单文件校验原理上无法覆盖的盲区：
  - 跨表类型冲突（时间型/文本型/数值型跨族判 ERROR，同族差异判 WARN）
  - 与字典类型的偏差汇总（整数落在「数值」字段、`是/否` 文本落在「布尔」字段均视为合规，不误报）
  - 关联键编码体系：比对前缀、长度、去重值交集；前缀不同判 ERROR（`GT-` vs `TBGT26-`），零交集判 WARN
  - 枚举取值跨表不一致
  - 退出码 0/1/2，支持 `--keys` 指定关联键、`--sample` 抽样
- **`references/physical-naming.md`** —— 物理名规范：双名制（中文标准名 ↔ 英文物理名一一对应）、ODS/DWD/DWS/ADS 分层与表名、字段后缀约定（`_code`/`_no`/`_date`/`_at`/`_qty`/`_amt`/`_price`/`_rate`/`_days`/`is_`）、缩写白名单、110+ 字段中英对照表、与 Excel 层的转换约定。
- **`references/ddl-standard.md`** —— DDL 建表规约：建表六要素、类型映射（MySQL 8 / StarRocks）、字段顺序六段式、主键/索引/分区策略、枚举落地（TINYINT vs 维表）、四层 DDL 示例、禁止事项、上线检查清单。
- **`references/sql-result-standard.md`** —— SQL 结果集规范：列名规则（必须 `AS`、禁单引号/数字后缀/裸列）、口径规则（时间差禁 `ABS()`、比率必须 `NULLIF` 且存小数、禁 `*100` 与 `%` 拼接、禁单位拼字符串）、schema 参数化、`delete_flag` 位置约定、副本收敛、文件头注释模板、49 个源码文件现状对照与迁移步骤。

### 变更

- `SKILL.md` 目标由三条底线扩为四条，新增「名实可落」。
- 适用场景补「数仓建表/DDL」「SQL 结果集规范化」。
- 路径选择表由 4 行扩为 7 行，覆盖 DDL、SQL 改造、多表体检。
- 新增核心规则第 7 条「数仓层与 SQL 层」，明确三层链路与各自校验方式。
- 第 3 节补充「跨表类型冲突必须用 `check_cross.py` 单独校验」。
- 常见错误速查新增 4 行 SQL 侧错误。

### 版本治理

- `VERSION` 升至 1.5.0；`field-dictionary.md`、`type-standard.md`、`mapping.md`、`example-migration.md` 同步标 v1.5（内容未改，仅版本同步）。
- `check_table.py` 版本号对齐 1.5.0（功能未变，仅随规范版本统一，避免一份规范内出现两个版本号）。

## [1.4.0] - 2026-11-23

### 修复（校验脚本 `scripts/check_table.py`）

以下缺陷均已用构造测试表复现并验证修复：

1. **结构类 ERROR 未计入结论与退出码**（最严重）
   - 现象：多 Sheet、合并单元格、重复列名被打印为 ERROR，但结尾仍输出「结论：通过（ERROR 0）」，退出码 0。
   - 原因：`structure_issues()` 的返回值只用于打印，从未参与 `err` 计数。
   - 影响：不合规表在 CI/批处理中假通过。
   - 修复：结构类问题统一纳入 ERROR/WARN 计数。
2. **布尔列全空不报错**
   - 现象：整列为空的布尔字段判定为 ✔。
   - 修复：布尔列出现空单元格判 ERROR，引用 `type-standard.md` 第二节第 4 条。
3. **不读 `number_format`，显示格式违规漏判**
   - 现象：日期列格式为 `yyyy/mm/dd` 仍判 ✔。
   - 修复：读取单元格 `number_format`，归一后比对白名单（`yyyy-mm-dd`、`yyyy-mm-dd hh:mm:ss`），并检出列内格式不统一。
4. **不检查不可见字符与首尾空格**
   - 现象：单号含零宽字符 `U+200B`、全角空格 `U+3000`、不换行空格 `U+00A0` 仍判 ✔。
   - 修复：编码/单号/电话列判 ERROR，其余列判 WARN；首尾空格单列统计。
5. **主键去重未归一化**
   - 现象：`GT-0001` 与 `gt-0001 `（尾空格）判「无重复」。
   - 修复：比较前清除不可见字符、合并连续空白、去首尾空格；重复判 ERROR，仅大小写不同判 WARN（编码是否区分大小写需业务确认）。
6. **表头不在第 1 行时无结构告警**
   - 现象：第 1 行为标题时被当作字段名，只报「字段名不在字典」，数据行数也算错。
   - 修复：新增表头位置检测；另新增空表头列、数据区空行分隔检测。
7. **百分点嫌疑阈值在小样本表漏判**
   - 现象：阈值 `max(3, 5%)` 导致 2~3 行的汇总表（全为 `92`）不报警。
   - 修复：改为按比例判定，率类 ≥5%、同环比类 ≥80% 即提示，取消绝对数量门槛。
8. **纯日期单元格被误判为日期时间**
   - 现象：openpyxl 把纯日期读成 `datetime(…, 0, 0)`，导致每个合法日期列都触发「应截断到日」WARN。
   - 修复：时间为 `00:00:00` 的 datetime 归为「日期」。

### 新增（已写入文档但此前无代码实现的规则）

- **数量 ↔ 主计量单位 配对**：有 `数量` 无 `主计量单位` 判 ERROR；反之判 WARN。
- **分析表必备列**：疑似分析表（含 `(%)`、`环比/同比`、`排名`）缺 `统计期间` / `统计日期` 判 WARN。
- **统计期间格式**：校验 `yyyy-mm` / `yyyy-Qn`，不符合时列出样本值。
- **枚举值域**：从字典「格式/规则」列的 `枚举：` 自动解析，越界判 ERROR；标注「等」的按开放枚举判 WARN（需登记）。
- **枚举别名**：按 `type-standard.md` 第二节第 5 条提示未归一写法（`平方→平方米`、`持平→平稳` 等）。
- **小数位上限**：金额 2 位、单价/均价 4 位、`(%)` 4 位、`(pp)` 2 位，超出判 WARN。
- **`--version` 参数** 与多文件汇总行。

### 变更

- 报告新增「显示格式」列，问题清单纳入结构类问题。
- 样本模式（`--sample`）在报告中显式提示主键与重复校验不完整。

### 版本治理

- 新增 `VERSION`（单一版本源）与本 `CHANGELOG.md`。
- `SKILL.md`、`field-dictionary.md`、`type-standard.md`、`mapping.md`、`example-migration.md` 同步标注 v1.4。

## [1.3] - 2026-11-19

- 修正 `单价(元)` / `基准单价(元)` 精度为 4 位小数，与 `type-standard.md` 一致。
- 新增 `scripts/check_table.py` 可执行校验器与 `example-migration.md` 改造示例。
- `mapping.md` 中 `总数量` 标 🔶（汇总口径未注明）。

## [1.2] 及更早

- 依据 2026-11-18 采购业务 12 表勘察建立字段字典、类型规范、映射表三件套。
