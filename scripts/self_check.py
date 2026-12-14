#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard 自检与回归入口。

用临时目录动态生成 Excel/SQL 样例，不需要把测试文件留在技能目录。
覆盖计划中的 T01–T07、C01–C02、S01–S04、D01–D04、G01–G02。

用法：
    python self_check.py [--source 源码目录]

退出码：0 全部通过；1 有失败；2 环境缺失（如 openpyxl）。
"""

from __future__ import annotations

import argparse
import collections
import csv
import datetime
import pathlib
import re
import subprocess
import sys
import tempfile

try:
    import openpyxl
except ImportError:
    print("缺少依赖 openpyxl，请先执行：pip install openpyxl", file=sys.stderr)
    raise SystemExit(2)

VERSION = "1.8.4"
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = HERE
DEFAULT_SOURCE = pathlib.Path(r"C:\Users\admin\Desktop\兔宝宝\源代码")


class Result:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.skipped = 0
        self.failures: list[str] = []

    def ok(self, name: str) -> None:
        self.passed += 1
        print(f"[PASS] {name}")

    def bad(self, name: str, detail: str) -> None:
        self.failed += 1
        self.failures.append(f"{name}: {detail}")
        print(f"[FAIL] {name}\n       {detail}")

    def skip(self, name: str, detail: str) -> None:
        self.skipped += 1
        print(f"[SKIP] {name}（{detail}）")


RESULT = Result()


def run(script: str, *args: object, cwd: pathlib.Path | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(SCRIPTS / script), *[str(a) for a in args]]
    return subprocess.run(
        cmd, cwd=str(cwd or SCRIPTS), text=True, encoding="utf-8",
        errors="replace", capture_output=True,
    )


def assert_proc(name: str, proc: subprocess.CompletedProcess, code: int,
                must: tuple[str, ...] = (), must_not: tuple[str, ...] = ()) -> None:
    out = (proc.stdout or "") + (proc.stderr or "")
    problems = []
    if proc.returncode != code:
        problems.append(f"退出码 {proc.returncode}，期望 {code}")
    for text in must:
        if text not in out:
            problems.append(f"缺少输出：{text!r}")
    for text in must_not:
        if text in out:
            problems.append(f"不应出现：{text!r}")
    if problems:
        tail = "\n".join(out.splitlines()[-12:])
        RESULT.bad(name, "；".join(problems) + f"\n       末尾输出：\n{tail}")
    else:
        RESULT.ok(name)


def save_book(path: pathlib.Path, header: list, rows: list[list], *,
              title: str = "明细", formats: dict[str, str] | None = None,
              extra_sheets: bool = False, merge: str = "") -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title
    ws.append(header)
    for row in rows:
        ws.append(row)
    for coord, fmt in (formats or {}).items():
        ws[coord].number_format = fmt
    if merge:
        ws.merge_cells(merge)
    if extra_sheets:
        wb.create_sheet("汇总").append(["x"])
    wb.save(path)


def make_fixtures(d: pathlib.Path) -> dict[str, pathlib.Path]:
    dt = lambda h: datetime.datetime(2026, 11, 23, h, 0, 0)
    day = lambda n: datetime.date(2026, 11, n)

    # T01 完全合规明细表
    f = d / "t01_ok.xlsx"
    save_book(f, ["采购单号", "供应商编码", "供应商名称", "数量", "主计量单位",
                  "采购金额(元)", "下单日期", "是否加急", "数据更新时间"], [
        ["CG202611230001", "GYS001", "甲公司", 10, "件", 1234.56, day(1), "是", dt(10)],
        ["CG202611230002", "GYS002", "乙公司", 20, "张", 2345.67, day(2), "否", dt(11)],
    ])

    # T02 多 Sheet + 合并单元格 + 重复列名
    f = d / "t02_struct.xlsx"
    save_book(f, ["采购单号", "采购单号", "供应商名称", "数据更新时间"], [
        ["CG001", "CG001", "甲公司", dt(10)],
        ["CG002", "CG002", "乙公司", dt(11)],
    ], extra_sheets=True, merge="C2:C3")

    # T03 表头尾空格 / 零宽字符 / 空列名
    f = d / "t03_header.xlsx"
    save_book(f, ["采购单号 ", "采购\u200b金额(元)", None, "数据更新时间"], [
        ["CG001", 100, "x", dt(10)],
    ])

    # T04 空数据表
    f = d / "t04_empty.xlsx"
    save_book(f, ["采购单号", "供应商编码", "供应商名称", "数量", "主计量单位",
                  "采购金额(元)", "下单日期", "是否加急", "数据更新时间"], [])

    # T05 外部工作簿公式
    f = d / "t05_formula.xlsx"
    save_book(f, ["采购单号", "采购金额(元)", "数据更新时间"], [
        ["CG001", 100, dt(10)],
    ])
    wb = openpyxl.load_workbook(f)
    wb.active["B2"] = "='[other.xlsx]Sheet1'!A1"
    wb.save(f)

    # T06a 主键尾空格重复
    f = d / "t06a_pk_tail.xlsx"
    save_book(f, ["采购单号", "数据更新时间"], [
        ["CG001", dt(10)], ["CG001 ", dt(11)],
    ])

    # T06b 仅大小写不同
    f = d / "t06b_pk_case.xlsx"
    save_book(f, ["采购单号", "数据更新时间"], [
        ["CG001", dt(10)], ["cg001", dt(11)],
    ])

    # T07 日期格式 / 布尔空 / 枚举越界 / 精度 / 百分点
    f = d / "t07_rules.xlsx"
    save_book(f, ["下单日期", "是否加急", "趋势判定", "采购金额(元)",
                  "计划交期及时交付率(%)", "数量", "主计量单位", "数据更新时间"], [
        [day(1), None, "异常", 1.234, 92, 10, "件", dt(10)],
        [day(2), "是", "上升", 2.5, 0.95, 20, "件", dt(11)],
    ], formats={"A2": "yyyy/mm/dd", "A3": "yyyy/mm/dd"})

    # C01 跨表类型冲突
    fa = d / "c01_date.xlsx"
    save_book(fa, ["下单日期", "采购单号", "数据更新时间"], [
        [day(1), "CG001", dt(10)], [day(2), "CG002", dt(11)],
    ])
    fb = d / "c01_text.xlsx"
    save_book(fb, ["下单日期", "采购单号", "数据更新时间"], [
        ["2026-11-01", "CG001", dt(10)], ["2026-11-02", "CG002", dt(11)],
    ])

    # C02 一空列 + 一正常列
    fc = d / "c02_empty.xlsx"
    save_book(fc, ["下单日期", "采购单号", "数据更新时间"], [
        [None, "CG001", dt(10)], [None, "CG002", dt(11)],
    ])

    # SQL 样例
    (d / "s01_outer.sql").write_text(
        "-- 报表名称：外层ABS测试\nSELECT ABS(DATEDIFF(a,b)) AS delay_days FROM t\n",
        encoding="utf-8")
    (d / "s02_nested.sql").write_text(
        "-- 报表名称：子查询测试\n"
        "SELECT x.delay_days AS delay_days FROM (\n"
        "  SELECT ABS(DATEDIFF(a,b)) AS delay_days,\n"
        "         amount * 100.0 / total AS rate\n"
        "  FROM t\n) x\n", encoding="utf-8")
    (d / "s03_inner_bare.sql").write_text(
        "-- 报表名称：内部裸列测试\n"
        "SELECT t.a AS a FROM (SELECT src.x FROM tab) t\n", encoding="utf-8")
    return {"ok": d / "t01_ok.xlsx", "c01a": fa, "c01b": fb, "c02": fc}


def check_table_cases(d: pathlib.Path, fs: dict[str, pathlib.Path]) -> None:
    p = run("check_table.py", fs["ok"], "--pk", "采购单号")
    assert_proc("T01 合规明细表无误报", p, 0, ("结论：通过", "ERROR 0，WARN 0"))

    p = run("check_table.py", d / "t02_struct.xlsx")
    assert_proc("T02 结构类 ERROR 计入退出码", p, 1,
                ("多个 Sheet", "合并单元格", "重复列名", "结论：不通过"))

    p = run("check_table.py", d / "t03_header.xlsx")
    assert_proc("T03 原始表头空格/不可见字符/空列", p, 1,
                ("表头首尾有空格", "表头含全角", "表头存在空列名"))

    p = run("check_table.py", d / "t04_empty.xlsx")
    assert_proc("T04 空数据表给出未验证提示", p, 0,
                ("数据区为 0 行", "类型与主键唯一性尚未验证"))

    p = run("check_table.py", d / "t05_formula.xlsx")
    assert_proc("T05 跨表/外部公式被拦截", p, 1, ("跨 Sheet/外部工作簿公式",))

    p = run("check_table.py", d / "t06a_pk_tail.xlsx", "--pk", "采购单号")
    assert_proc("T06a 主键尾空格重复判 ERROR", p, 1, ("主键重复",))
    p = run("check_table.py", d / "t06b_pk_case.xlsx", "--pk", "采购单号")
    assert_proc("T06b 仅大小写差异判 WARN", p, 0, ("仅大小写不同",))

    p = run("check_table.py", d / "t07_rules.xlsx")
    assert_proc("T07 日期/布尔/枚举/精度/百分点规则", p, 1,
                ("日期显示格式", "布尔列不得为空", "枚举取值越界",
                 "小数位", "疑似按百分点存储"))

    p = run("check_table.py", d / "t01_ok.xlsx", "--sample", "-1")
    assert_proc("T08 非法参数返回 2", p, 2, ("--sample 不能为负数",))


def check_cross_cases(d: pathlib.Path, fs: dict[str, pathlib.Path]) -> None:
    p = run("check_cross.py", fs["c01a"], fs["c01b"])
    assert_proc("C01 跨表类型冲突", p, 1, ("跨表类型冲突", "下单日期"))

    p = run("check_cross.py", fs["c01a"], fs["c02"])
    assert_proc("C02 空列不参与类型冲突", p, 0, ("结论：通过",),
                ("跨表类型冲突",))


def check_sql_cases(d: pathlib.Path, source: pathlib.Path | None) -> None:
    p = run("check_sql.py", d / "s01_outer.sql", "--no-cross")
    assert_proc("S01 最外层 ABS", p, 1, ("ABS 抹掉时间方向",))

    p = run("check_sql.py", d / "s02_nested.sql", "--no-cross")
    assert_proc("S02 子查询 ABS/*100/除零", p, 1,
                ("SELECT：扫描 2 个", "最外层 1 个", "ABS 抹掉时间方向",
                 "按百分点输出", "除法无零保护"))

    p = run("check_sql.py", d / "s03_inner_bare.sql", "--no-cross")
    assert_proc("S03 子查询裸列不算最终输出", p, 0,
                ("最终输出列：1 个", "裸列 0"), ("裸列无别名",))

    if source is None or not source.is_dir():
        RESULT.skip("S04 源码别名清单不扩张", "未提供有效 --source")
        return
    alias_csv = d / "aliases.csv"
    # 历史报表基线只包含 .txt；后续新增的辅助 .sql/.workbuddy 备份不应改变这份回归基线
    ignored = {".workbuddy", ".git", "__pycache__", "node_modules", ".venv", "venv", "工作脚本归档"}
    targets = []
    if source.is_dir():
        for p in source.rglob("*.txt"):
            rel = p.relative_to(source)
            if not any(part in ignored for part in rel.parts):
                targets.append(p)
    else:
        targets = [source]
    targets = sorted(targets)
    if not targets:
        RESULT.skip("S04 源码别名清单不扩张", "源码目录没有 .txt")
        return
    p = run("check_sql.py", *targets, "--no-cross", "--dump-aliases", alias_csv)
    out = (p.stdout or "") + (p.stderr or "")
    scanned = sum(int(n) for n in re.findall(r"SELECT：扫描 (\d+) 个", out))
    outer = sum(int(n) for n in re.findall(r"最外层 (\d+) 个", out))
    if p.returncode == 1 and "49 个文件" in out and scanned == 266 and outer == 53:
        RESULT.ok("S04a 源码全量扫描（266 个 SELECT / 最外层 53 个 / 49 文件）")
    else:
        RESULT.bad("S04a 源码全量扫描",
                   f"退出码 {p.returncode}，文件数/扫描数不符：实际扫描 {scanned}，"
                   f"最外层 {outer}，期望 266/53，且应为 49 个文件")
    if alias_csv.is_file():
        rows = list(csv.DictReader(alias_csv.open(encoding="utf-8-sig")))
        aliases = {r["别名"] for r in rows if r.get("别名")}
        if len(aliases) == 266:
            RESULT.ok("S04b 最终输出唯一别名保持 266 个")
        else:
            RESULT.bad("S04b 最终输出唯一别名保持 266 个",
                       f"实际 {len(aliases)} 个，别名清单或外层识别发生变化")
    else:
        RESULT.bad("S04b 最终输出唯一别名保持 266 个", "未生成别名 CSV")


def check_dict_cases(d: pathlib.Path) -> None:
    p = run("gen_dict_csv.py", "--check")
    assert_proc("D01 字典 CSV 与 md 一致", p, 0, ("CSV 与 md 源文件一致：是",))

    bad = d / "tampered.csv"
    bad.write_bytes((ROOT / "references" / "field-dictionary.csv").read_bytes()
                    .replace(b"purchase_amt", b"stale_purchase_amt", 1))
    p = run("gen_dict_csv.py", "--check", "--out", bad)
    assert_proc("D02a 篡改后的 CSV 被判陈旧", p, 1,
                ("CSV 与 md 源文件一致：否",))

    p = run("gen_dict_csv.py", "--check", "--out", d / "missing.csv")
    assert_proc("D02b CSV 不存在时失败", p, 1, ("CSV 不存在",))

    dict_md = d / "dict.md"
    phys_md = d / "physical.md"
    dict_md.write_bytes((ROOT / "references" / "field-dictionary.md").read_bytes())
    phys_text = (ROOT / "references" / "physical-naming.md").read_text(encoding="utf-8")
    phys_text = phys_text.replace(
        "## 五、",
        "| `采购单号` | `po_no_conflict` | 重复映射测试 |\n\n## 五、", 1)
    phys_md.write_text(phys_text, encoding="utf-8")
    p = run("gen_dict_csv.py", "--dict", dict_md, "--physical", phys_md,
            "--check", "--out", d / "x.csv")
    assert_proc("D03 同一中文名映射两个物理名", p, 2, ("物理名映射冲突",))

    phys_text2 = (ROOT / "references" / "physical-naming.md").read_text(encoding="utf-8")
    phys_text2 = phys_text2.replace(
        "| 供应商编码 | `supplier_code` | 文本 |",
        "| 供应商编码 | `po_no` | 文本 |", 1)
    phys_md2 = d / "physical_dup.md"
    phys_md2.write_text(phys_text2, encoding="utf-8")
    p = run("gen_dict_csv.py", "--dict", dict_md, "--physical", phys_md2,
            "--check", "--out", d / "x2.csv")
    assert_proc("D04 不同中文字段占用同一物理名", p, 1, ("物理名重复映射",))


def check_ddl_cases(d: pathlib.Path) -> None:
    fields = "采购单号:pk,供应商编码,数量,主计量单位,采购金额(元)"
    p = run("gen_ddl.py", "--table", "dwd_pur_test_df", "--comment",
            "采购测试表（粒度：单号）", "--fields", fields)
    assert_proc("G01a MySQL DDL 正例", p, 0,
                ("CREATE TABLE dwd_pur_test_df", "po_no", "DECIMAL(18,2)"))

    p = run("gen_ddl.py", "--table", "dws_pur_test_1m", "--comment",
            "汇总测试表", "--fields", fields, "--dialect", "starrocks")
    assert_proc("G01b StarRocks DDL 正例", p, 0,
                ("ENGINE=OLAP", "DISTRIBUTED BY HASH(po_no)"))

    p = run("gen_ddl.py", "--table", "bad-table", "--fields", fields)
    assert_proc("G02a 非法表名被拒绝", p, 2, ("表名",))

    p = run("gen_ddl.py", "--table", "dwd_t", "--fields", "采购单号:pk,采购单号")
    assert_proc("G02b 重复字段被拒绝", p, 2, ("重复",))

    p = run("gen_ddl.py", "--table", "dwd_t", "--fields",
            "采购单号:pk,采购金额(元):bogus")
    assert_proc("G02c 未知修饰符被拒绝", p, 2, ("修饰符",))

    p = run("gen_ddl.py", "--table", "dwd_t", "--fields",
            "采购单号:pk,采购金额(元):dec(abc)")
    assert_proc("G02d 非法精度被拒绝", p, 2, ("精度",))

    p = run("gen_ddl.py", "--table", "dwd_t", "--comment", "供应商's表",
            "--fields", fields)
    assert_proc("G02e 表注释单引号被转义", p, 0, ("供应商''s表",))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ap = argparse.ArgumentParser(description="table-naming-standard 自检与回归")
    ap.add_argument("--source", default=str(DEFAULT_SOURCE), help="源码 SQL 目录，用于别名清单回归")
    ap.add_argument("--version", action="version", version=f"self_check.py {VERSION}")
    args = ap.parse_args()

    source = pathlib.Path(args.source) if args.source else None
    print(f"# table-naming-standard 自检 v{VERSION}")
    print()

    with tempfile.TemporaryDirectory(prefix="tns_selfcheck_") as tmp:
        d = pathlib.Path(tmp)
        fs = make_fixtures(d)
        check_table_cases(d, fs)
        check_cross_cases(d, fs)
        check_sql_cases(d, source)
        check_dict_cases(d)
        check_ddl_cases(d)

    print()
    print(f"**自检汇总：PASS {RESULT.passed}，FAIL {RESULT.failed}，SKIP {RESULT.skipped}**")
    if RESULT.failed:
        print()
        print("失败项：")
        for f in RESULT.failures:
            print(f"- {f}")
    return 0 if RESULT.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
