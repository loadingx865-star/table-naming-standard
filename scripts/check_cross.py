#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard 跨表一致性校验器 v1.7.0

补 check_table.py 的原理性盲区：单文件校验发现不了“同名字段在不同表中类型不一致”、
“关联键编码体系不一致”这类跨表问题（SKILL.md 第 3 节标注为最高优先级）。

用法：
    python check_cross.py 表1.xlsx 表2.xlsx [表3.xlsx ...]
        [--dict 字典路径] [--keys SKU编码,采购单号] [--sample N]

退出码：0 无 ERROR；1 存在 ERROR；2 参数/字典错误。
依赖：openpyxl；复用同目录 check_table.py 的读表与字典解析。
"""

from __future__ import annotations

import argparse
import collections
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_table as ct  # noqa: E402

VERSION = "1.7.0"

# 类型族：同族内不一致判 WARN，跨族判 ERROR
TYPE_FAMILY = {
    "日期": "时间",
    "日期时间": "时间",
    "文本日期": "文本",
    "文本": "文本",
    "整数": "数值",
    "数值": "数值",
    "混型": "混型",
    "空列": "空列",
}

FAMILY_DESC = {"时间": "时间型", "文本": "文本型", "数值": "数值型", "混型": "混型", "空列": "空列"}


def canonical_type(st: ct.ColStat) -> str:
    """把列的真实取值分布归纳成一个可比较的类型。"""
    c = st.counts
    total = sum(c.values()) - c.get("空", 0) - c.get("占位", 0)
    if total <= 0:
        return "空列"

    def share(*keys: str) -> float:
        return sum(c.get(k, 0) for k in keys) / total

    if share("日期") + share("日期时间") >= 0.99:
        return "日期时间" if c.get("日期时间", 0) > c.get("日期", 0) else "日期"
    if share("整数") + share("小数") >= 0.99:
        return "整数" if c.get("小数", 0) == 0 else "数值"
    if share("文本-日期", "文本-日期时间") >= 0.99:
        return "文本日期"
    if share("文本", "文本-数字") >= 0.99:
        return "文本"
    return "混型"


def dict_compatible(kind: str, spec_type: str) -> bool:
    """整数落在『数值』字段下、是/否文本落在『布尔』字段下，都属规范内实现，不算类型不符。"""
    if kind == spec_type:
        return True
    if spec_type == "数值" and kind == "整数":
        return True
    if spec_type == "布尔" and kind == "文本":
        return True
    return False


def code_profile(st: ct.ColStat) -> dict | None:
    """提取编码类字段的形态特征：前缀分布、长度分布、去重值集合。"""
    vals = [str(v).strip() for v in st.values if isinstance(v, str) and str(v).strip()]
    if not vals:
        return None
    prefixes = collections.Counter(
        (re.match(r"^[A-Za-z]+", v).group(0).upper() if re.match(r"^[A-Za-z]+", v) else "")
        for v in vals
    )
    lengths = collections.Counter(len(v) for v in vals)
    top_prefix, top_n = prefixes.most_common(1)[0]
    return {
        "n": len(vals),
        "prefix": top_prefix,
        "prefix_share": top_n / len(vals),
        "length": lengths.most_common(1)[0][0],
        "values": set(vals),
        "sample": vals[0],
    }


def scan_file(path: pathlib.Path, sample: int):
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb[wb.sheetnames[0]]
    header, stats, nrows, _ = ct.read_sheet(ws, sample)
    cols = {name: stats[j] for j, name in enumerate(header) if name}
    wb.close()
    return header, cols, nrows


def check_cross(paths: list[pathlib.Path], fields: dict, keys: list[str], sample: int):
    issues: list[tuple[str, str, str]] = []  # (level, 字段, 说明)
    tables = []
    for p in paths:
        try:
            header, cols, nrows = scan_file(p, sample)
        except Exception as exc:
            issues.append(("ERROR", "—", f"{p.name} 无法读取：{exc}"))
            continue
        tables.append({"name": p.name, "header": header, "cols": cols, "rows": nrows})

    if len(tables) < 2:
        return tables, issues

    all_names = collections.OrderedDict()
    for t in tables:
        for name in t["cols"]:
            all_names.setdefault(name, None)

    # 1) 跨表类型冲突
    for name in all_names:
        present = [(t["name"], canonical_type(t["cols"][name])) for t in tables if name in t["cols"]]
        # 空列没有可比较的真实类型，不能和另一张表的正常类型构成冲突
        present = [(n, k) for n, k in present if k != "空列"]
        if len(present) < 2:
            continue
        kinds = {k for _, k in present}
        if len(kinds) <= 1:
            continue
        fams = {TYPE_FAMILY.get(k, "混型") for k in kinds}
        detail = "、".join(f"{n}={k}" for n, k in present)
        if len(fams) > 1:
            issues.append(("ERROR", name, f"跨表类型冲突（{'/'.join(FAMILY_DESC.get(f, f) for f in fams)}）：{detail}"))
        else:
            issues.append(("WARN", name, f"同族类型不一致：{detail}"))

    # 2) 与字典类型不符（跨表汇总后统一报告）
    for name in all_names:
        spec, _ = ct.resolve_type(name, fields)
        if not spec:
            continue
        bad = []
        for t in tables:
            if name not in t["cols"]:
                continue
            kind = canonical_type(t["cols"][name])
            if kind == "空列":
                continue
            if not dict_compatible(kind, spec.type):
                bad.append(f"{t['name']}={kind}")
        if bad:
            issues.append(("WARN", name, f"与字典类型 {spec.type} 不符：{'、'.join(bad)}"))

    # 3) 关联键编码体系
    key_names = keys or [n for n in all_names if ct.CODE_NAME_RE.search(n)]
    for name in key_names:
        profs = []
        for t in tables:
            if name in t["cols"]:
                pr = code_profile(t["cols"][name])
                if pr:
                    profs.append((t["name"], pr))
        if len(profs) < 2:
            continue

        top_prefixes = {pr["prefix"] for _, pr in profs if pr["prefix_share"] >= 0.8}
        if len(top_prefixes) > 1:
            detail = "、".join(f"{n}={pr['prefix']}…（{pr['sample']}）" for n, pr in profs)
            issues.append(("ERROR", name, f"编码前缀体系不一致，JOIN 前须建对照表：{detail}"))

        lengths = {pr["length"] for _, pr in profs}
        if len(lengths) > 1:
            detail = "、".join(f"{n} 长度 {pr['length']}（{pr['sample']}）" for n, pr in profs)
            issues.append(("WARN", name, f"编码长度不一致，确认是否同一体系：{detail}"))

        base = profs[0][1]["values"]
        for n, pr in profs[1:]:
            if pr["n"] >= 10 and len(base) >= 10:
                overlap = len(base & pr["values"])
                if overlap == 0:
                    issues.append(("WARN", name, f"{profs[0][0]} 与 {n} 取值零交集，疑似不同编码体系，确认后再 JOIN"))

    # 4) 枚举值域跨表不一致
    for name in all_names:
        spec, _ = ct.resolve_type(name, fields)
        if not spec or not spec.enum:
            continue
        per_table = {}
        for t in tables:
            if name in t["cols"]:
                vals = set(t["cols"][name].strings)
                if vals:
                    per_table[t["name"]] = vals
        if len(per_table) < 2:
            continue
        inconsistent = {n: sorted(v - set(spec.enum)) for n, v in per_table.items()}
        inconsistent = {n: v for n, v in inconsistent.items() if v}
        if inconsistent:
            detail = "；".join(f"{n} 越界 {v}" for n, v in inconsistent.items())
            issues.append(("WARN", name, f"枚举取值跨表不一致：{detail}"))

    return tables, issues


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    default_dict = pathlib.Path(__file__).resolve().parent.parent / "references" / "field-dictionary.md"
    ap = argparse.ArgumentParser(description="跨表类型冲突与关联键编码体系校验")
    ap.add_argument("files", nargs="+", help="参与校验的 xlsx 文件（至少 2 个）")
    ap.add_argument("--dict", dest="dict_path", default=str(default_dict), help="字段字典路径")
    ap.add_argument("--keys", default="", help="关联键字段，逗号分隔；缺省自动识别 编码/单号/电话 结尾的字段")
    ap.add_argument("--sample", type=int, default=0, help="每表只扫描前 N 行，0=全部")
    ap.add_argument("--version", action="version", version=f"check_cross.py {VERSION}")
    args = ap.parse_args()

    if args.sample < 0:
        print("--sample 不能为负数", file=sys.stderr)
        return 2
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("缺少依赖 openpyxl，请先执行：pip install openpyxl", file=sys.stderr)
        return 2

    if len(args.files) < 2:
        print("跨表校验至少需要 2 个文件", file=sys.stderr)
        return 2

    dict_path = pathlib.Path(args.dict_path)
    if not dict_path.is_file():
        print(f"字典文件不存在：{dict_path}", file=sys.stderr)
        return 2
    try:
        fields = ct.load_dictionary(dict_path)
    except Exception as exc:
        print(f"字典解析失败：{exc}", file=sys.stderr)
        return 2

    paths = [pathlib.Path(f) for f in args.files]
    keys = [k.strip() for k in args.keys.split(",") if k.strip()]
    tables, issues = check_cross(paths, fields, keys, args.sample)

    print("# 跨表一致性校验报告")
    print()
    print(f"- 参与表：{len(tables)} 个")
    for t in tables:
        print(f"  - {t['name']}（{t['rows']} 行 × {len(t['header'])} 列）")
    common = set(tables[0]["cols"]) if tables else set()
    for t in tables[1:]:
        common &= set(t["cols"])
    print(f"- 共有字段：{len(common)} 个")
    if args.sample:
        print(f"- ⚠ 样本模式：每表仅扫描前 {args.sample} 行，编码重叠判断不完整")
    print()

    print("## 问题清单")
    print()
    if not issues:
        print("无跨表冲突。")
    else:
        print("| 级别 | 字段 | 问题 |")
        print("|---|---|---|")
        order = {"ERROR": 0, "WARN": 1}
        for lv, name, msg in sorted(issues, key=lambda x: order.get(x[0], 2)):
            print(f"| {lv} | {name} | {msg} |")

    err = sum(1 for lv, _, _ in issues if lv == "ERROR")
    warn = sum(1 for lv, _, _ in issues if lv == "WARN")
    print()
    print(f"**结论：{'不通过' if err else '通过'}**（ERROR {err}，WARN {warn}）")
    return 1 if err else 0


if __name__ == "__main__":
    raise SystemExit(main())
