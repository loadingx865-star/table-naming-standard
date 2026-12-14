# table-naming-standard — 兔宝宝供应链公司建表统一规范（WorkBuddy Skill）

> 当前版本：**1.8.9**（版本单一来源见 `VERSION`，逐版变更见 `CHANGELOG.md`）
>
> 当前 BI 项目的数仓开发标准以 `references/warehouse-development-standard.md` 为准：ODS/DIM/DWD/DWS/ADS 表名统一 `_di/_df` 后缀，所有物化表保留 `etl_time` 审计字段。

兔宝宝供应链公司 Excel/数据表与数仓建表统一规范，封装为 WorkBuddy 用户级 Skill，解决四类统一管理问题：

1. **同义不同名**：中文含义相同但字段名写法不一致（供应商/供应商名称/供应厂家）→ 标准字段字典 + 旧名映射
2. **同名不同型**：同名字段跨表类型不一致（日期存文本、编码丢前导零、布尔值混用）→ 类型规范细则
3. **同名异义**：同一指标多口径混用（下单/采购、计划交期/修正交期）→ 口径标注与 ⚠️ 待确认清单
4. **SQL 与数仓脱节**：报表 SQL 结果集与数仓物理名、DDL 无法追溯 → SQL 结果集/物理名/DDL 规约

## 目录结构

```
table-naming-standard/
├── SKILL.md                      # 主规范：核心规则 + 工作流程
├── VERSION                       # 版本单一来源（当前 1.8.9）
├── CHANGELOG.md                  # 逐版变更记录
├── README.md                     # 仓库说明
├── references/
│   ├── field-dictionary.md       # 历史供应链标准字段字典
│   ├── field-dictionary.csv      # 历史字典 CSV 版
│   ├── mapping.md                # 旧字段名 → 标准名映射
│   ├── type-standard.md          # 类型规范细则
│   ├── sql-result-standard.md    # 报表 SQL 结果集规范
│   ├── warehouse-development-standard.md  # 当前 BI 项目数仓开发标准（优先）
│   ├── physical-naming.md        # 历史供应链物理名规范
│   ├── ddl-standard.md           # DDL 类型/索引/分区结构规约
│   ├── alias-mapping.md          # 别名映射表
│   └── example-migration.md      # 旧表迁移示例
└── scripts/
    ├── check_table.py            # Excel 表结构与字段类型校验
    ├── check_cross.py            # 跨表字段/类型一致性校验
    ├── check_sql.py              # SQL 结果集规范校验
    ├── gen_ddl.py                # 旧供应链字典 DDL 生成
    ├── gen_dict_csv.py           # 字典 md → CSV 生成
    └── self_check.py             # skill 自检入口（28 项）
```

## 安装（WorkBuddy 用户级）

将整个 `table-naming-standard/` 文件夹放到：

```
C:\Users\<用户名>\.workbuddy\skills\table-naming-standard\
```

重启会话后自动生效；对话中出现「建表 / 新表 / 字段名 / 字段类型 / 报表SQL / CREATE TABLE / 数仓建表」等触发词时自动加载。

## 更新流程

1. 修改 skill 文件（或由 WorkBuddy 会话优化调整）
2. 将变更同步到本仓库并提交推送
3. 团队成员 `git pull` 后覆盖本地 `.workbuddy\skills\` 下同名文件夹

## 基于的勘察依据

2026-11-18 对采购业务 12 张 Excel 表的字段勘察（18 组同义不同名对照、3 处列名与内容错位、日期文本型等），后续按实际建表需求持续扩充字典。

> ⚠️ 本仓库为私有仓库，含公司业务字段与枚举值，请勿公开或外传。
