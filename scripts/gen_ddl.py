#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard DDL 生成器 v1.7.0

按 references/ddl-standard.md 与 field-dictionary.csv 生成 CREATE TABLE，
保证物理名、类型、精度、中文 COMMENT 全部来自字典，不手写、不漂移。

用法：
    python gen_ddl.py --table dwd_pur_purchase_order_detail_df \
        --comment "采购订单明细宽表（粒度：单号+行号）" \
        --fields "采购单号:pk,明细行号:pk,供应商编码,供应商名称,数量,主计量单位,采购金额(元),延期天数"

字段修饰符（写在中文名后面，冒号分隔）：
    :pk        主键（自动 NOT NULL，并进入 PRIMARY KEY）
    :nn        非空
    :varchar(n) 覆盖文本长度
    :dec(m,d)  覆盖数值精度

依赖：同目录 field-dictionary.csv（由 gen_dict_csv.py 生成）。
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import re
import sys

VERSION = "1.7.0"

TABLE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
MODIFIER_RE = re.compile(r"(?:varchar|dec)\(\d+(?:,\d+)?\)", re.I)

NUMERIC_DECIMAL = {"_amt": 2, "_rate": 4, "_pp": 2, "_price": 4}


def load_dict(path: pathlib.Path) -> dict[str, dict]:
    with open(path, encoding="utf-8-sig") as f:
        return {r["标准中文名"]: r for r in csv.DictReader(f)}


def varchar_len(ph: str) -> int:
    if ph.endswith("_code") or ph.endswith("_no"):
        return 64
    if ph.endswith("_name"):
        return 128
    if ph == "remark" or ph.endswith("_remark"):
        return 500
    return 128


def sql_type(row: dict, override: str | None) -> str:
    if override:
        return override
    t = row["类型"]
    ph = row["英文物理名"]
    if t == "文本":
        if ph == "stat_period":
            return "CHAR(7)"
        return f"VARCHAR({varchar_len(ph)})"
    if t == "日期":
        return "DATE"
    if t == "日期时间":
        return "DATETIME"
    if t == "整数":
        return "BIGINT"
    if t == "数值":
        if ph.endswith("_rate"):
            return "DECIMAL(6,4)"
        if ph.endswith("_pp"):
            return "DECIMAL(6,2)"
        dec = row.get("小数位") or ""
        if not dec:
            for suf, d in NUMERIC_DECIMAL.items():
                if ph.endswith(suf):
                    dec = str(d)
                    break
        dec = dec or "4"
        return f"DECIMAL(18,{dec})"
    if t == "布尔":
        return "TINYINT(1)"
    return "VARCHAR(128)"


def parse_fields(spec: str):
    out = []
    for raw in spec.split(","):
        item = raw.strip()
        if not item:
            continue
        parts = item.split(":")
        cn = parts[0].strip()
        mods = [p.strip() for p in parts[1:] if p.strip()]
        override = ""
        for m in mods:
            low = m.lower()
            if low in ("pk", "nn"):
                continue
            mm = re.fullmatch(r"(varchar|dec)\((.*)\)", m, re.I)
            if not mm:
                raise ValueError(f"未知字段修饰符：{m}（只允许 :pk/:nn/:varchar(n)/:dec(m,d)）")
            args = [a.strip() for a in mm.group(2).split(",")]
            if not all(a.isdigit() for a in args):
                raise ValueError(f"非法精度参数：{m}（必须为数字）")
            if mm.group(1).lower() == "varchar":
                if len(args) != 1 or int(args[0]) <= 0:
                    raise ValueError(f"非法文本长度：{m}")
                override = f"VARCHAR({args[0]})"
            else:
                if len(args) != 2 or int(args[0]) <= int(args[1]) or int(args[1]) < 0:
                    raise ValueError(f"非法 DECIMAL 精度：{m}（须形如 dec(18,2)）")
                override = f"DECIMAL({args[0]},{args[1]})"
        out.append({"cn": cn, "mods": mods, "override": override})
    return out


DERIVED_PATTERNS = (
    (re.compile(r"^(.+)环比变动\(pp\)$"), "_mom_pp", "2"),
    (re.compile(r"^(.+)同比变动\(pp\)$"), "_yoy_pp", "2"),
    (re.compile(r"^(.+)同比变动幅度\(%\)$"), "_yoy_change_rate", "4"),
    (re.compile(r"^(.+)环比\(%\)$"), "_mom_rate", "4"),
    (re.compile(r"^(.+)同比\(%\)$"), "_yoy_rate", "4"),
)


def _lookup_base(base: str, dic: dict[str, dict]) -> dict | None:
    """派生指标的基名可能不带单位后缀，逐个候选尝试。"""
    for cand in (base, f"{base}(%)", f"{base}(元)"):
        if cand in dic:
            return dic[cand]
    return None


def resolve_field(cn: str, dic: dict[str, dict]) -> dict | None:
    """字典直查；未命中则按 physical-naming.md 的派生规则合成。"""
    if cn in dic:
        return dic[cn]
    for pat, suffix, dec in DERIVED_PATTERNS:
        m = pat.match(cn)
        if m:
            base = _lookup_base(m.group(1), dic)
            if base:
                return {
                    "标准中文名": cn,
                    "英文物理名": base["英文物理名"] + suffix,
                    "类型": "数值",
                    "小数位": dec,
                    "格式规则": f"派生指标，{dec} 位小数",
                    "说明": "",
                }
    m = re.match(r"^累计(.+)金额\(元\)$", cn)
    if m:
        base = _lookup_base(f"{m.group(1)}金额", dic)
        if base:
            return {
                "标准中文名": cn,
                "英文物理名": "cum_" + base["英文物理名"],
                "类型": "数值",
                "小数位": "2",
                "格式规则": "累计口径，金额 2 位小数",
                "说明": "",
            }
    return None


def make_comment(row: dict) -> str:
    """COMMENT 用「中文名 + 格式/口径」，不搬字典的「说明」列（那是迁移备注，不是字段含义）。"""
    cn = row["标准中文名"]
    rule = (row.get("格式规则") or "").strip()
    if rule in ("", "—", "-"):
        rule = ""
    else:
        rule = re.sub(r"^\s*枚举\s*[：:]\s*", "", rule)
        rule = re.sub(r"\s+", " ", rule)
    text = f"{cn}；{rule}" if rule else cn
    return text.replace("'", "''")[:90]


def build_ddl(table: str, comment: str, fields, dic, dialect: str) -> str:
    if not TABLE_NAME_RE.fullmatch(table):
        raise ValueError(f"表名不合规：{table}（只允许小写 snake_case，如 dwd_pur_order_detail_df）")
    comment = re.sub(r"\s+", " ", (comment or table)).strip() or table
    safe_comment = comment.replace("'", "''")
    cols, pks = [], []
    errors = []
    seen_cn: set[str] = set()
    seen_ph: set[str] = set()
    for f in fields:
        if f["cn"] in seen_cn:
            raise ValueError(f"字段重复：{f['cn']}")
        seen_cn.add(f["cn"])
        row = resolve_field(f["cn"], dic)
        if not row:
            errors.append(f["cn"])
            continue
        ph = row["英文物理名"]
        if not ph:
            raise ValueError(f"字段缺英文物理名：{f['cn']}，请先运行 gen_dict_csv.py")
        if ph in seen_ph:
            raise ValueError(f"物理名重复：{ph}（由字段 {f['cn']} 重复引入）")
        seen_ph.add(ph)
        is_pk = "pk" in f["mods"]
        not_null = is_pk or "nn" in f["mods"]
        if is_pk:
            pks.append(ph)
        ctype = sql_type(row, f["override"])
        parts = [f"  {ph}".ljust(22), ctype.ljust(16)]
        if not_null:
            parts.append("NOT NULL")
        if row["类型"] == "布尔":
            parts.append("DEFAULT 0")
        note = make_comment(row)
        parts.append(f"COMMENT '{note}'")
        cols.append(" ".join(p for p in parts if p).rstrip())

    if errors:
        raise KeyError("、".join(errors))
    if not pks:
        raise ValueError("未指定主键（用 :pk 标记）")

    has_updated = any((resolve_field(f["cn"], dic) or {}).get("英文物理名") == "updated_at" for f in fields)
    if not has_updated:
        cols.append("  updated_at".ljust(22) + "DATETIME".ljust(16) + "NOT NULL COMMENT '数据更新时间'")

    lines = [f"CREATE TABLE {table} ("]
    lines.append(",\n".join(cols))
    lines.append(f"  , PRIMARY KEY ({', '.join(pks)})")
    for f in fields:
        row = resolve_field(f["cn"], dic)
        if not row:
            continue
        ph = row["英文物理名"]
        if ph in pks:
            continue
        if row["类型"] == "文本" and (ph.endswith("_code") or ph.endswith("_no")):
            lines.append(f"  , KEY idx_{ph} ({ph})")
    if dialect == "starrocks":
        lines.append(") ENGINE=OLAP")
        lines.append(f"PRIMARY KEY ({', '.join(pks)})")
        lines.append(f"COMMENT '{safe_comment}'")
        lines.append(f"DISTRIBUTED BY HASH({pks[0]}) BUCKETS 8;")
    else:
        lines.append(f") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='{safe_comment}';")
    return "\n".join(lines)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    base = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="按字段字典生成 CREATE TABLE")
    ap.add_argument("--table", required=True, help="物理表名，如 dwd_pur_purchase_order_detail_df")
    ap.add_argument("--comment", default="", help="表注释（含粒度）")
    ap.add_argument("--fields", required=True, help="中文字段清单，逗号分隔，可带 :pk/:nn")
    ap.add_argument("--dict", default=str(base / "references" / "field-dictionary.csv"))
    ap.add_argument("--dialect", choices=["mysql", "starrocks"], default="mysql")
    ap.add_argument("--out", default="", help="输出文件；缺省打印到stdout")
    ap.add_argument("--version", action="version", version=f"gen_ddl.py {VERSION}")
    args = ap.parse_args()

    dict_path = pathlib.Path(args.dict)
    if not dict_path.is_file():
        print(f"字典 CSV 不存在：{dict_path}\n先运行 gen_dict_csv.py 生成", file=sys.stderr)
        return 2

    dic = load_dict(dict_path)
    try:
        ddl = build_ddl(args.table, args.comment or args.table, parse_fields(args.fields), dic, args.dialect)
    except KeyError as exc:
        print(f"字段不在字典：{exc}\n请走 SKILL.md 第 6 节新增字段流程，或检查名称是否与字典完全一致", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.out:
        pathlib.Path(args.out).write_text(ddl + "\n", encoding="utf-8")
        print(f"已写入：{args.out}")
    else:
        print(ddl)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
