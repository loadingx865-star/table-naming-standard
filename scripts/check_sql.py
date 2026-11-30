#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard SQL 结果集校验器 v1.7.0

按 references/sql-result-standard.md 校验报表 SQL，在提交前拦住：
ABS 抹掉时间方向、比率 *100 与 '%' 拼接、除法无零保护、单引号别名、
数字后缀别名、裸列、UAT schema 硬编码、业务枚举硬编码、副本命名、缺文件头注释；
并跨文件检测同义异名 / 同名异义。

用法：
    python check_sql.py 文件或目录 [更多...]
        [--style auto|camel|snake] [--columns] [--dump-aliases out.csv]
        [--no-cross]

退出码：0 无 ERROR；1 存在 ERROR；2 参数错误。
依赖：仅标准库。

v1.7.0：口径安全规则覆盖子查询/CTE；别名清单与裸列统计仍只针对最外层结果集。
"""

from __future__ import annotations

import argparse
import collections
import csv
import pathlib
import re
import sys

VERSION = "1.7.0"

SQL_KEYWORDS = {
    "select", "from", "where", "group", "order", "by", "having", "union", "all",
    "distinct", "as", "on", "join", "left", "right", "inner", "outer", "cross",
    "case", "when", "then", "else", "end", "and", "or", "not", "null", "is",
    "in", "like", "between", "exists", "asc", "desc", "limit", "offset",
}

ALIAS_AS_RE = re.compile(
    r"\s+as\s+('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|[A-Za-z_]\w*)\s*$",
    re.I,
)
ALIAS_IMPLICIT_RE = re.compile(r"^(.*\S)\s+([A-Za-z_]\w*)\s*$", re.S)
BARE_COL_RE = re.compile(r"^[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$")
NUM_SUFFIX_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\d$")
CAMEL_RE = re.compile(r"^[a-z]+[A-Z]")
DIVISION_RE = re.compile(r"/")
PCT_HUNDRED_RE = re.compile(r"\*\s*100(\.0+)?\b")
SCHEMA_RE = re.compile(r"\b(uat_[a-z0-9_]+|[a-z0-9_]+_uat)\s*\.", re.I)
IN_LIST_RE = re.compile(r"\bin\s*\(\s*(?:'[^']*'\s*,\s*)*'[^']*'\s*\)", re.I)
COPY_NAME_RE = re.compile(r"(sql\d+\.(txt|sql)$|_优化|_最终|副本|copy|备份)", re.I)


def strip_comments(sql: str) -> str:
    """去掉 -- 与 /* */ 注释，用空格填充以保持偏移与行号不变。"""
    out: list[str] = []
    i, n, quote = 0, len(sql), None
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if quote:
            out.append(ch)
            if ch == quote:
                if nxt == quote:
                    out.append(nxt)
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in "'\"`":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "-" and nxt == "-":
            j = sql.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
            continue
        if ch == "/" and nxt == "*":
            j = sql.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if c == "\n" else " " for c in sql[i:j]))
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def tokenize(sql: str):
    toks = []
    depth, i, n = 0, 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "'\"`":
            q, j = ch, i + 1
            while j < n:
                if sql[j] == q:
                    if j + 1 < n and sql[j + 1] == q:
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            toks.append(("str", sql[i:j], depth, i))
            i = j
            continue
        if ch == "(":
            toks.append(("(", ch, depth, i))
            depth += 1
            i += 1
            continue
        if ch == ")":
            depth -= 1
            toks.append((")", ch, depth, i))
            i += 1
            continue
        if ch.isalnum() or ch == "_":
            j = i
            while j < n and (sql[j].isalnum() or sql[j] in "_."):
                j += 1
            toks.append(("word", sql[i:j], depth, i))
            i = j
            continue
        toks.append(("punct", ch, depth, i))
        i += 1
    return toks


def split_top_level(text: str) -> list[str]:
    parts, cur = [], []
    depth, i, n, quote = 0, 0, len(text), None
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if quote:
            cur.append(ch)
            if ch == quote:
                if nxt == quote:
                    cur.append(nxt)
                    i += 2
                    continue
                quote = None
            i += 1
            continue
        if ch in "'\"`":
            quote = ch
            cur.append(ch)
            i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    if "".join(cur).strip():
        parts.append("".join(cur))
    return parts


def line_of(sql: str, pos: int) -> int:
    return sql.count("\n", 0, pos) + 1


def extract_selects(sql: str):
    """返回全部 SELECT 列表：[(list_start, list_end, select_pos, depth)]。

    子查询也必须做 ABS/百分比/除零等安全检查；depth 用于把“最终输出列”
    与内部计算列区分开，避免把子查询裸列误当报表输出。
    """
    toks = tokenize(sql)
    stack = []
    found = []
    for kind, txt, depth, pos in toks:
        if kind != "word":
            continue
        low = txt.lower()
        if low == "select":
            stack.append([depth, pos + len(txt), pos])
        elif low in ("from", "union", "except", "intersect", "into"):
            if stack and stack[-1][0] == depth:
                st = stack.pop()
                found.append((st[1], pos, st[2], st[0]))
    while stack:
        st = stack.pop()
        found.append((st[1], len(sql), st[2], st[0]))
    return sorted(found, key=lambda x: x[2])


def parse_select_list(sql: str, start: int, end: int):
    """拆分 SELECT 列表，返回 [(expr, alias, alias_raw, item_pos)]。"""
    items = []
    offset = start
    for raw in split_top_level(sql[start:end]):
        item = raw.strip()
        lead = raw.find(item) if item else 0
        item_pos = offset + max(lead, 0)
        offset += len(raw) + 1
        if not item:
            continue
        expr, alias, alias_raw = item, None, None
        m = ALIAS_AS_RE.search(item)
        if m:
            alias_raw = m.group(1)
            alias = m.group(1).strip("'\"`")
            expr = item[: m.start()].strip()
        else:
            m2 = ALIAS_IMPLICIT_RE.match(item)
            if m2 and ("(" in m2.group(1) or ")" in m2.group(1)) \
                    and m2.group(2).lower() not in SQL_KEYWORDS:
                alias_raw = m2.group(2)
                alias = m2.group(2)
                expr = m2.group(1).strip()
        for kw in ("distinct", "all"):
            if expr.lower().startswith(kw + " "):
                expr = expr[len(kw) + 1:].strip()
        pre = item[: m.start()].strip() if m else None
        items.append({
            "expr": expr,
            "alias": alias,
            "alias_raw": alias_raw,
            "item": item,
            "pos": item_pos,
            "expr_prefix": pre,
        })
    return items


def check_item(sql: str, item: dict) -> list[tuple[str, str]]:
    issues = []
    expr = item["expr"]
    alias = item["alias"]
    upper = expr.upper()
    ln = line_of(sql, item["pos"])

    if item["alias_raw"] and item["alias_raw"][0] in "'\"":
        issues.append(("ERROR", f"L{ln} 单引号/双引号别名 {item['alias_raw']}，不符合标准标识符"))

    if alias and NUM_SUFFIX_RE.match(alias):
        issues.append(("WARN", f"L{ln} 别名以数字结尾：{alias}（口径必须进名字）"))

    if "ABS(" in upper and ("DATEDIFF(" in upper or "TIMESTAMPDIFF(" in upper):
        issues.append(("ERROR", f"L{ln} ABS 抹掉时间方向：{alias or expr[:30]}，应保号并改名为 _delay_days / _remain_days"))

    if "'%'" in expr:
        issues.append(("ERROR", f"L{ln} 把 % 拼进字符串：{alias or expr[:30]}，百分比应为数值"))

    if PCT_HUNDRED_RE.search(expr):
        issues.append(("WARN", f"L{ln} 按百分点输出（*100）：{alias or expr[:30]}，应存小数"))

    if DIVISION_RE.search(expr) and "NULLIF" not in upper and "IFNULL" not in upper \
            and not re.search(r"/\s*\d", expr):
        issues.append(("WARN", f"L{ln} 除法无零保护：{alias or expr[:30]}，应包 NULLIF"))

    return issues


def is_bare_column(item: dict) -> bool:
    return item["alias"] is None and bool(BARE_COL_RE.match(item["expr"])) \
        and item["expr"].lower() not in SQL_KEYWORDS


def is_wildcard(item: dict) -> bool:
    e = item["expr"].strip()
    return e == "*" or e.endswith(".*")


def check_file(path: pathlib.Path, style: str):
    raw = path.read_text(encoding="utf-8", errors="ignore")
    sql = strip_comments(raw)
    issues: list[tuple[str, str]] = []
    aliases: list[dict] = []
    bare: list[dict] = []
    wild: list[str] = []

    selects = extract_selects(sql)
    if not selects:
        issues.append(("WARN", "未识别到 SELECT 语句（可能不是查询文件）"))

    for start, end, spos, depth in selects:
        for item in parse_select_list(sql, start, end):
            # 通配与裸列只约束最终输出；子查询内部的普通列引用不是报表列头
            if depth == 0 and is_wildcard(item):
                wild.append(item["expr"].strip())
                continue
            if depth == 0 and is_bare_column(item):
                bare.append({"expr": item["expr"], "line": line_of(sql, item["pos"])})
                continue
            # 口径与危险表达式在所有层级都必须检查
            for lv, msg in check_item(sql, item):
                issues.append((lv, msg))
            # alias-mapping 与跨文件冲突仍只基于最终输出列，保持口径稳定
            if depth == 0 and item["alias"]:
                aliases.append({
                    "alias": item["alias"],
                    "expr": re.sub(r"\s+", " ", item["expr"])[:120],
                    "line": line_of(sql, item["pos"]),
                })

    if wild:
        issues.append(("WARN", f"{len(wild)} 处使用 * 通配（输出列不稳定）：{'、'.join(sorted(set(wild))[:3])}"))

    if bare:
        sample = "、".join(b["expr"] for b in bare[:4])
        issues.append(("WARN", f"{len(bare)} 个裸列无别名（输出列名随源表结构漂移）：{sample}"
                               f"{' 等' if len(bare) > 4 else ''}"))

    schemes = sorted({m.group(1).lower() for m in SCHEMA_RE.finditer(sql)})
    if schemes:
        issues.append(("WARN", f"硬编码环境 schema：{'、'.join(schemes)}（应参数化）"))

    for m in IN_LIST_RE.finditer(sql):
        nums = re.findall(r"'([^']*)'", m.group(0))
        if len(nums) >= 3:
            issues.append(("WARN", f"L{line_of(sql, m.start())} 硬编码业务枚举 {len(nums)} 个：{', '.join(nums[:5])}…（应走维表或参数）"))

    if COPY_NAME_RE.search(path.name):
        issues.append(("WARN", f"文件名为副本形态：{path.name}（应收敛为单文件 + 版本库）"))

    if not re.search(r"报表名称|口径说明|=====", "\n".join(raw.splitlines()[:40])):
        issues.append(("WARN", "缺文件头注释（报表名称/业务域/粒度/口径/负责人）"))

    if style != "auto":
        camel = [a["alias"] for a in aliases if CAMEL_RE.match(a["alias"])]
        snake = [a["alias"] for a in aliases if "_" in a["alias"]]
        if style == "snake" and camel:
            issues.append(("WARN", f"风格要求 snake_case，仍有 {len(camel)} 个驼峰别名：{'、'.join(camel[:5])}"))
        if style == "camel" and snake:
            issues.append(("WARN", f"风格要求 camelCase，仍有 {len(snake)} 个下划线别名：{'、'.join(snake[:5])}"))

    return {
        "path": path,
        "statements": len(selects),
        "outer_statements": sum(1 for s in selects if s[3] == 0),
        "aliases": aliases,
        "bare": bare,
        "issues": issues,
        "raw": raw,
    }


IGNORE_DIRS = {".workbuddy", ".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}


def collect_files(targets: list[str]) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for t in targets:
        p = pathlib.Path(t)
        if p.is_dir():
            for x in p.rglob("*"):
                if not x.is_file() or x.suffix.lower() not in (".sql", ".txt"):
                    continue
                rel = x.relative_to(p)
                if any(part in IGNORE_DIRS for part in rel.parts):
                    continue
                out.append(x)
        elif p.is_file():
            out.append(p)
    return sorted(dict.fromkeys(out))


def cross_check(results) -> list[tuple[str, str]]:
    """同义异名：同一源字段出现多个别名；同名异义：同一别名指向多个不同列。"""
    alias2cols = collections.defaultdict(set)
    src2alias = collections.defaultdict(set)
    for r in results:
        for a in r["aliases"]:
            expr = a["expr"].strip()
            if not BARE_COL_RE.match(expr):
                continue
            low = expr.lower()
            if low in ("null", "true", "false"):
                continue
            src2alias[low].add(a["alias"])
            alias2cols[a["alias"]].add(low.split(".")[-1])

    out = []
    for src, als in sorted(src2alias.items()):
        if len(als) > 1:
            out.append(("WARN", f"同义异名：{src} 出现 {len(als)} 种别名 → {'、'.join(sorted(als))}"))
    for al, cols in sorted(alias2cols.items()):
        if len(cols) > 1:
            out.append(("WARN", f"同名异义：别名 {al} 指向 {len(cols)} 个不同列 → {'、'.join(sorted(cols))}"))
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(description="按 table-naming-standard 校验报表 SQL 的结果集命名与口径")
    ap.add_argument("targets", nargs="+", help="SQL/文本文件或目录")
    ap.add_argument("--style", choices=["auto", "camel", "snake"], default="auto",
                    help="别名风格要求；auto 只做统计不判定")
    ap.add_argument("--columns", action="store_true", help="打印输出列清单")
    ap.add_argument("--dump-aliases", default="", help="把「文件,行号,源字段,别名」导出为 CSV")
    ap.add_argument("--no-cross", action="store_true", help="跳过跨文件同义异名/同名异义检测")
    ap.add_argument("--version", action="version", version=f"check_sql.py {VERSION}")
    args = ap.parse_args()

    files = collect_files(args.targets)
    if not files:
        print("未找到 .sql/.txt 文件", file=sys.stderr)
        return 2

    results = []
    total_err = total_warn = 0
    for p in files:
        try:
            r = check_file(p, args.style)
        except Exception as exc:
            print(f"# {p.name}")
            print()
            print(f"- **[ERROR]** 解析失败：{exc}")
            print()
            total_err += 1
            continue
        results.append(r)
        err = sum(1 for lv, _ in r["issues"] if lv == "ERROR")
        warn = sum(1 for lv, _ in r["issues"] if lv == "WARN")
        total_err += err
        total_warn += warn

        print(f"# {p.name}")
        print()
        camel = sum(1 for a in r["aliases"] if CAMEL_RE.match(a["alias"]))
        snake = sum(1 for a in r["aliases"] if "_" in a["alias"])
        total_cols = len(r["aliases"]) + len(r["bare"])
        print(f"- SELECT：扫描 {r['statements']} 个（含子查询；最外层 {r['outer_statements']} 个）；"
              f"最终输出列：{total_cols} 个"
              f"（已命名 {len(r['aliases'])}：驼峰 {camel}、下划线 {snake}；裸列 {len(r['bare'])}）")
        print(f"- 结论：{'不通过' if err else '通过'}（ERROR {err}，WARN {warn}）")
        print()

        if r["issues"]:
            print("| 级别 | 问题 |")
            print("|---|---|")
            for lv, msg in r["issues"]:
                print(f"| {lv} | {msg} |")
            print()

        if args.columns and r["aliases"]:
            print("| 行 | 别名 | 表达式 |")
            print("|---|---|---|")
            for a in r["aliases"]:
                print(f"| {a['line']} | {a['alias']} | `{a['expr']}` |")
            print()

    if not args.no_cross and len(results) > 1:
        cross = cross_check(results)
        print("# 跨文件别名冲突")
        print()
        if cross:
            print("| 级别 | 问题 |")
            print("|---|---|")
            for lv, msg in cross:
                print(f"| {lv} | {msg} |")
            print()
        else:
            print("无。")
            print()

    if args.dump_aliases:
        with open(args.dump_aliases, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["文件", "行号", "源字段或表达式", "别名"])
            for r in results:
                for a in r["aliases"]:
                    w.writerow([r["path"].name, a["line"], a["expr"], a["alias"]])
        print(f"已导出别名清单：{args.dump_aliases}")

    print(f"**汇总：{len(results)} 个文件，ERROR {total_err}，WARN {total_warn}**")
    return 1 if total_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
