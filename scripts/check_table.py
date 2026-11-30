#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard 表结构校验器 v1.7.0

按 references/field-dictionary.md 与 references/type-standard.md 校验 Excel：
字段名、真实类型、显示格式、占位符、不可见字符、布尔取值域、枚举值域、
百分比存储口径、精度、百分点嫌疑、主键、表结构。

用法：
    python check_table.py 表.xlsx [表2.xlsx ...]
        [--dict 字典路径] [--pk 采购单号,明细行号] [--sample N] [--detail]

退出码：0 无 ERROR；1 存在 ERROR；2 参数/字典错误。
依赖：openpyxl（pip install openpyxl）

v1.7.0：上线前加固：表头原始空格/不可见字符、跨表公式、空数据表、依赖与参数预检。
v1.5.0：版本号随规范对齐，功能未变。
v1.4.0 相对 v1.3 的变更（详见 CHANGELOG.md）：
- 修复：结构类 ERROR（多 Sheet、合并单元格、重复列名）未计入结论与退出码，导致假通过
- 修复：布尔列全空不报错
- 修复：不读 number_format，日期显示格式违规漏判
- 修复：不检查不可见字符与首尾空格
- 修复：主键去重未归一化，大小写/尾空格差异漏判
- 修复：表头不在第 1 行时无结构告警
- 修复：百分点嫌疑阈值 max(3, 5%) 在小样本表漏判
- 新增：数量↔主计量单位配对、分析表统计期间/统计日期、统计期间格式
- 新增：枚举值域（从字典「格式/规则」列的「枚举：」解析）与枚举别名提示
- 新增：金额/单价/百分比/pp 的小数位上限检查
- 新增：空表头列、空行分隔检测
"""

from __future__ import annotations

import argparse
import collections
import datetime
import pathlib
import re
import sys

VERSION = "1.7.0"

TYPE_NAMES = {"文本", "日期", "日期时间", "数值", "整数", "布尔"}

PLACEHOLDERS = {"—", "——", "--", "-", "/", "N/A", "n/a", "NA", "无", "待定"}
PLACEHOLDER_EXTRA = {"null", "none", "nan", "n/a", "na"}

DATE_RE = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}$")
DATETIME_RE = re.compile(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}[ T]\d{1,2}:\d{2}(:\d{2})?$")
NUM_RE = re.compile(r"^-?\d+(\.\d+)?$")
CODE_NAME_RE = re.compile(r"(编码|单号|电话)$")
INVISIBLE_RE = re.compile(r"[\u3000\u00a0\u200b\u200c\u200d\ufeff]")

# 显示格式白名单（已归一：小写、去转义符、去 locale 前缀、取分号前段）
FMT_DATE = re.compile(r"^yyyy-mm-dd$")
FMT_DATETIME = re.compile(r"^yyyy-mm-dd h{1,2}:mm:ss$")
FMT_NUMBER = re.compile(r"^(general|0|#,##0|0\.0+|#,##0\.0+)$")

# 精度上限（小数位）；按字段名匹配，先匹配者优先
PRECISION_RULES = (
    (re.compile(r"单价|均价"), 4),
    (re.compile(r"\(元\)$"), 2),
    (re.compile(r"\(%\)$"), 4),
    (re.compile(r"\(pp\)$"), 2),
)

# 枚举别名（来源：type-standard.md 第二节第 5 条「值别名必须先归一」）
ALIAS_HINTS: dict[str, dict[str, str]] = {
    "主计量单位": {"平方": "平方米"},
    "供应层级": {"一级": "一级供应商", "二级": "二级供应商"},
    "供应商等级": {"A": "A类", "B": "B类"},
    "计价方式": {"按平方米": "按面积", "按件": "按数量"},
    "趋势判定": {"持平": "平稳"},
}

# 派生指标字段：按规则视同已登记
DERIVED_PATTERNS = (
    re.compile(r"^.+?(环比|同比)\(%\)$"),
    re.compile(r"^.+?(环比|同比)变动\(pp\)$"),
    re.compile(r"^.+?同比变动幅度\(%\)$"),
    re.compile(r"^累计.+?金额\(元\)$"),
)

PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$|^\d{4}-Q[1-4]$")

FieldSpec = collections.namedtuple("FieldSpec", "type enum enum_open")


class ColStat:
    """单列扫描结果。"""

    __slots__ = ("counts", "placeholders", "strings", "numbers", "formats", "values",
                 "lead_trail", "invisible")

    def __init__(self) -> None:
        self.counts = collections.Counter()
        self.placeholders = collections.Counter()
        self.strings = collections.Counter()
        self.numbers: list[float] = []
        self.formats = collections.Counter()
        self.values: list = []
        self.lead_trail = 0
        self.invisible = 0


# ---------------------------------------------------------------- 字典解析

def _parse_enum(rule: str) -> tuple[set[str] | None, bool]:
    """从「格式/规则」列解析枚举值。返回 (值集合, 是否开放枚举)。"""
    if not rule:
        return None, False
    if "枚举开放" in rule:
        return None, True
    m = re.search(r"(?:枚举|品类)\s*[：:]\s*(.+)", rule)
    if not m:
        return None, False
    body = m.group(1).strip()
    is_open = body.endswith("等") or "开放" in body
    body = re.sub(r"等$", "", body).strip()
    vals = {v.strip() for v in re.split(r"[/、,，]", body) if v.strip()}
    return (vals or None), is_open


def load_dictionary(path: pathlib.Path) -> dict[str, FieldSpec]:
    """解析 field-dictionary.md 的四列表格，返回 {标准字段名: FieldSpec}。"""
    fields: dict[str, FieldSpec] = {}
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 2 or cells[1] not in TYPE_NAMES:
            continue
        name = cells[0].lstrip("★●").strip()
        if not name:
            continue
        rule = cells[2] if len(cells) > 2 else ""
        enum, enum_open = _parse_enum(rule)
        spec = FieldSpec(cells[1], enum, enum_open)
        for part in name.split("/"):
            part = part.strip()
            if part and part not in fields:
                fields[part] = spec
    return fields


def resolve_type(name: str, fields: dict[str, FieldSpec]) -> tuple[FieldSpec | None, str]:
    if name in fields:
        return fields[name], "字典"
    for pat in DERIVED_PATTERNS:
        if pat.match(name):
            return FieldSpec("数值", None, False), "派生规则"
    return None, ""


# ---------------------------------------------------------------- 值分类

def classify(v) -> str:
    if v is None:
        return "空"
    if isinstance(v, bool):
        return "布尔"
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return "空"
        if s in PLACEHOLDERS or s.lower() in PLACEHOLDER_EXTRA:
            return "占位"
        if DATETIME_RE.match(s):
            return "文本-日期时间"
        if DATE_RE.match(s):
            return "文本-日期"
        if NUM_RE.match(s):
            return "文本-数字"
        return "文本"
    if isinstance(v, datetime.datetime):
        # Excel 的纯日期单元格读出来带 00:00:00，不能因此判成日期时间
        if v.time() == datetime.time(0, 0):
            return "日期"
        return "日期时间"
    if isinstance(v, datetime.date):
        return "日期"
    if isinstance(v, int):
        return "整数"
    if isinstance(v, float):
        return "整数" if v.is_integer() else "小数"
    return "其他"


def normalize_format(fmt: str | None) -> str:
    if not fmt:
        return "general"
    s = fmt.lower().replace("\\", "")
    s = re.sub(r"\[[^\]]*\]", "", s)
    s = s.split(";")[0].strip()
    return s or "general"


def decimal_places(x: float) -> int:
    s = f"{x:.10f}".rstrip("0")
    return len(s.split(".")[1]) if "." in s else 0


# ---------------------------------------------------------------- 读表

def read_sheet(ws, max_rows: int):
    header: list[str] = []
    first_row = next(ws.iter_rows(min_row=1, max_row=1), ())
    for cell in first_row:
        header.append("" if cell.value is None else str(cell.value).strip())
    while header and header[-1] == "":
        header.pop()

    ncol = len(header)
    stats = [ColStat() for _ in range(ncol)]
    nrows = 0
    inner_blanks = 0
    pending_blank = 0

    last_row = ws.max_row if not max_rows else min(ws.max_row, 1 + max_rows)
    for r in range(2, last_row + 1):
        if max_rows and nrows >= max_rows:
            break
        cells = [ws.cell(row=r, column=c) for c in range(1, ncol + 1)]
        values = [c.value for c in cells]
        if all(v is None or (isinstance(v, str) and not v.strip()) for v in values):
            pending_blank += 1
            continue
        if pending_blank:
            inner_blanks += pending_blank
            pending_blank = 0
        nrows += 1
        for j, cell in enumerate(cells):
            v = cell.value
            st = stats[j]
            label = classify(v)
            st.counts[label] += 1
            st.values.append(v)
            if v is not None and not (isinstance(v, str) and not v.strip()):
                st.formats[normalize_format(cell.number_format)] += 1
            if label == "占位":
                st.placeholders[str(v).strip()] += 1
            elif label.startswith("文本"):
                s = str(v)
                st.strings[s.strip()] += 1
                if s != s.strip():
                    st.lead_trail += 1
                if INVISIBLE_RE.search(s):
                    st.invisible += 1
            elif label in ("整数", "小数"):
                st.numbers.append(float(v))

    return header, stats, nrows, inner_blanks


# ---------------------------------------------------------------- 列级校验

def _pct_suspect(name: str, numbers: list[float]) -> tuple[int, int] | None:
    """判断 (%) 列是否按百分点存储。返回 (可疑数, 非零数)。"""
    nz = [x for x in numbers if x != 0]
    if not nz:
        return None
    big = [x for x in nz if abs(x) > 1.5]
    if not big:
        return None
    ratio = len(big) / len(nz)
    is_growth = bool(re.search(r"同比|环比|变动幅度", name))
    threshold = 0.8 if is_growth else 0.05
    if ratio >= threshold:
        return len(big), len(nz)
    return None


def column_issues(name: str, spec: FieldSpec | None, st: ColStat) -> list[tuple[str, str]]:
    issues: list[tuple[str, str]] = []

    def add(level: str, msg: str) -> None:
        issues.append((level, msg))

    counts = st.counts
    is_code = bool(CODE_NAME_RE.search(name))

    if spec is None:
        add("ERROR", "字段名不在字典，需按 mapping.md 归一或走新增字段流程")
        _share_issues(issues, st, is_code)
        return issues

    expected = spec.type

    if expected == "文本":
        num = counts.get("整数", 0) + counts.get("小数", 0)
        if num:
            level = "ERROR" if is_code else "WARN"
            hint = ("编码/单号/电话列存成数值会丢前导零，必须转文本" if is_code
                    else "文本列混入数值，确认字段类型")
            add(level, f"{num} 个单元格是数值：{hint}")
        if counts.get("文本-日期", 0) or counts.get("文本-日期时间", 0):
            add("WARN", "文本列含日期形态字符串，确认是否日期字段误登记为文本")
    elif expected in ("数值", "整数"):
        if counts.get("文本", 0):
            add("ERROR", f"{counts['文本']} 个单元格是普通文本，无法参与计算")
        if counts.get("文本-日期", 0) or counts.get("文本-日期时间", 0):
            add("ERROR", "数值列含日期文本，疑似列内容与列名错位")
        if counts.get("文本-数字", 0):
            add("ERROR", f"{counts['文本-数字']} 个单元格是文本型数字，需转数值")
        if expected == "整数" and counts.get("小数", 0):
            add("ERROR", f"{counts['小数']} 个非整数值，整数列不得含小数")
        if counts.get("布尔", 0):
            add("WARN", "布尔值混入数值列")
    elif expected == "日期":
        if counts.get("文本-日期", 0) or counts.get("文本-日期时间", 0):
            add("ERROR", "日期以文本存储，需转真日期")
        if counts.get("日期时间", 0):
            add("WARN", f"{counts['日期时间']} 个单元格为日期时间，仅日期字段应截断到日（勿用 00:00:00 伪装）")
        if counts.get("文本", 0):
            add("ERROR", f"{counts['文本']} 个单元格是非日期文本")
    elif expected == "日期时间":
        if counts.get("文本-日期", 0) or counts.get("文本-日期时间", 0):
            add("ERROR", "日期时间以文本存储，需转真日期时间")
        if counts.get("日期", 0):
            add("WARN", "仅日期值、缺少时刻；确认是否应登记为日期类型")
    elif expected == "布尔":
        off = {k: v for k, v in counts.items() if k not in ("空", "占位", "文本") and v}
        if off:
            add("ERROR", "布尔列出现非文本取值，需统一为 是/否")
        unwanted = {v: c for v, c in st.strings.items() if v not in ("是", "否")}
        if unwanted:
            sample = "、".join(f"{v}×{c}" for v, c in list(unwanted.items())[:5])
            add("ERROR", f"布尔取值域外（仅允许 是/否）：{sample}")
        if counts.get("空", 0):
            add("ERROR", f"{counts['空']} 个空单元格，布尔列不得为空（未知须改用三值枚举或另设原因字段）")
        if sum(st.placeholders.values()):
            sample = "、".join(f"{v}×{c}" for v, c in st.placeholders.most_common(3))
            add("ERROR", f"布尔列用占位符代替取值：{sample}")

    # 枚举值域
    if spec.enum and expected == "文本" and st.strings:
        hints = ALIAS_HINTS.get(name, {})
        alias_hit = {v: c for v, c in st.strings.items() if v in hints}
        if alias_hit:
            pairs = "、".join(f"{v}→{hints[v]}×{c}" for v, c in list(alias_hit.items())[:5])
            add("WARN", f"枚举别名未归一：{pairs}")
        out = {v: c for v, c in st.strings.items()
               if v not in spec.enum and v not in hints}
        if out:
            sample = "、".join(f"{v}×{c}" for v, c in list(out.items())[:5])
            if spec.enum_open:
                add("WARN", f"枚举开放，出现未登记取值（需补入字典）：{sample}")
            else:
                add("ERROR", f"枚举取值越界（允许 {'/'.join(sorted(spec.enum))}）：{sample}")

    # 显示格式
    if expected in ("日期", "日期时间", "数值", "整数") and st.formats:
        real_fmts = {f for f in st.formats if f != "general"}
        dominant = st.formats.most_common(1)[0][0]
        if expected == "日期":
            if dominant != "general" and not FMT_DATE.match(dominant):
                add("WARN", f"日期显示格式为 {dominant}，规范要求 yyyy-mm-dd")
        elif expected == "日期时间":
            if dominant != "general" and not FMT_DATETIME.match(dominant):
                add("WARN", f"日期时间显示格式为 {dominant}，规范要求 yyyy-mm-dd hh:mm:ss")
        else:
            bad = {f for f in real_fmts if not FMT_NUMBER.match(f)}
            if bad:
                add("WARN", f"数值显示格式异常：{'、'.join(sorted(bad)[:3])}（不得带单位或 %）")
        if len(real_fmts) > 1 and expected in ("日期", "日期时间"):
            add("WARN", f"列内显示格式不统一：{'、'.join(sorted(real_fmts)[:4])}")

    # 精度
    if expected == "数值" and st.numbers:
        for pat, limit in PRECISION_RULES:
            if pat.search(name):
                worst = max(decimal_places(x) for x in st.numbers)
                if worst > limit:
                    add("WARN", f"小数位 {worst} 位，超出该字段上限 {limit} 位")
                break

    # 百分点嫌疑
    if expected == "数值" and "(%)" in name:
        suspect = _pct_suspect(name, st.numbers)
        if suspect:
            hit, total = suspect
            add("WARN", f"{hit}/{total} 个非零值绝对值 >1.5，疑似按百分点存储，迁移需 ÷100（pp 列不除）")

    _share_issues(issues, st, is_code)

    if counts.get("占位", 0) and expected != "布尔":
        sample = "、".join(f"{v}×{c}" for v, c in st.placeholders.most_common(4))
        add("WARN", f"占位符 {counts['占位']} 个（{sample}），应改为空单元格")

    return issues


def _share_issues(issues: list[tuple[str, str]], st: ColStat, is_code: bool) -> None:
    """所有类型共用的文本卫生检查。"""
    if st.lead_trail:
        level = "ERROR" if is_code else "WARN"
        issues.append((level, f"{st.lead_trail} 个值首尾有空格，须 TRIM 清除"))
    if st.invisible:
        level = "ERROR" if is_code else "WARN"
        issues.append((level, f"{st.invisible} 个值含全角空格/不换行空格/零宽字符，须清除（会导致关联失败）"))


# ---------------------------------------------------------------- 结构校验

def header_position_issue(ws) -> str | None:
    counts = []
    for r in range(1, min(ws.max_row, 3) + 1):
        n = 0
        for c in range(1, min(ws.max_column, 80) + 1):
            v = ws.cell(row=r, column=c).value
            if v is not None and str(v).strip() != "":
                n += 1
        counts.append(n)
    if len(counts) >= 2 and counts[0] == 1 and counts[1] >= 3:
        return (f"第 1 行仅 1 个非空单元格、第 2 行有 {counts[1]} 个，"
                f"疑似表头不在第 1 行（规范要求表头固定第 1 行且单级）")
    return None


def header_name_issues(ws, header: list[str]) -> list[tuple[str, str]]:
    """读取原始表头；read_sheet 会为匹配字典做 strip，但不能因此放过原始空格。"""
    issues: list[tuple[str, str]] = []
    if not header:
        issues.append(("ERROR", "未识别到表头（第 1 行必须有非空字段名）"))
        return issues
    for j in range(1, len(header) + 1):
        raw = ws.cell(row=1, column=j).value
        if raw is None:
            continue  # 空表头由 structure_issues 统一报告
        if not isinstance(raw, str):
            issues.append(("ERROR", f"第 {j} 列表头不是文本：{raw!r}"))
            continue
        if raw != raw.strip():
            issues.append(("ERROR", f"第 {j} 列表头首尾有空格：{raw!r}，须清除后再匹配字典"))
        if INVISIBLE_RE.search(raw):
            issues.append(("ERROR", f"第 {j} 列表头含全角/不换行空格或零宽字符：{raw!r}"))
    return issues


def cross_formula_issues(path: pathlib.Path) -> list[tuple[str, str]]:
    """data_only=True 看不到公式，另读公式视图，拦截跨 Sheet/外部工作簿引用。"""
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=False, read_only=True)
    try:
        ws = wb[wb.sheetnames[0]]
        hits = []
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if isinstance(v, str) and v.startswith("=") and ("!" in v or "[" in v):
                    hits.append((cell.coordinate, v[:80]))
        if hits:
            sample = "；".join(f"{coord}={formula}" for coord, formula in hits[:3])
            return [("ERROR", f"存在 {len(hits)} 个跨 Sheet/外部工作簿公式，导出前须复制为值：{sample}")]
        return []
    finally:
        wb.close()


def structure_issues(ws, header: list[str], nsheets: int, inner_blanks: int) -> list[tuple[str, str]]:
    issues: list[tuple[str, str]] = []
    if nsheets > 1:
        issues.append(("ERROR", f"多个 Sheet：{'、'.join(ws.parent.sheetnames)}（规范要求单 Sheet）"))
    if ws.merged_cells.ranges:
        issues.append(("ERROR", f"存在合并单元格 {len(ws.merged_cells.ranges)} 处"))

    pos = header_position_issue(ws)
    if pos:
        issues.append(("ERROR", pos))

    blank_cols = [str(j + 1) for j, h in enumerate(header) if not h]
    if blank_cols:
        issues.append(("ERROR", f"表头存在空列名，位于第 {'、'.join(blank_cols)} 列（未命名字段无法入库）"))

    hidden_rows = [r for r, d in ws.row_dimensions.items() if d.hidden]
    hidden_cols = [c for c, d in ws.column_dimensions.items() if d.hidden]
    if hidden_rows:
        issues.append(("WARN", f"存在隐藏行 {len(hidden_rows)} 行"))
    if hidden_cols:
        issues.append(("WARN", f"存在隐藏列 {len(hidden_cols)} 列"))

    dup = [h for h, c in collections.Counter(h for h in header if h).items() if c > 1]
    if dup:
        issues.append(("ERROR", f"重复列名：{'、'.join(dup)}"))

    if inner_blanks:
        issues.append(("WARN", f"数据区存在 {inner_blanks} 个空行分隔（规范要求无空行分隔）"))

    if ws.max_column and ws.max_column > len(header):
        issues.append(("WARN", f"表头右侧有 {ws.max_column - len(header)} 个空尾列（max_column={ws.max_column}）"))
    return issues


def required_issues(header: list[str], detail: bool) -> list[tuple[str, str]]:
    issues: list[tuple[str, str]] = []
    if "数据更新时间" not in header:
        issues.append(("WARN", "缺少必备列 数据更新时间（日期时间）"))
    if "供应商名称" in header and "供应商编码" not in header:
        issues.append(("WARN", "有供应商名称但缺 供应商编码，无法与主数据关联"))
    if "数量" in header and "主计量单位" not in header:
        issues.append(("ERROR", "有 数量 列但缺 主计量单位，计量单位无处存放（禁止写成 数量(件)）"))
    if "主计量单位" in header and "数量" not in header:
        issues.append(("WARN", "有 主计量单位 但无 数量 列，确认是否残留列"))
    if detail and "明细行号" not in header:
        issues.append(("WARN", "明细表缺 明细行号，复合主键无法保证行唯一"))
    return issues


def analysis_table_issues(header: list[str], stats: list[ColStat]) -> list[tuple[str, str]]:
    """疑似分析表时，校验 统计期间 / 统计日期 与期间格式。"""
    issues: list[tuple[str, str]] = []
    looks_analysis = any(
        re.search(r"\(%\)$", h) or re.search(r"环比|同比", h) or h.endswith("排名")
        for h in header
    )
    if not looks_analysis:
        return issues
    if "统计期间" not in header:
        issues.append(("WARN", "疑似分析表但缺 统计期间（yyyy-mm 或 yyyy-Qn 文本）"))
    if "统计日期" not in header:
        issues.append(("WARN", "疑似分析表但缺 统计日期（数据基准日）"))
    if "统计期间" in header:
        j = header.index("统计期间")
        bad = [s for s in stats[j].strings if not PERIOD_RE.match(s)]
        if bad:
            issues.append(("WARN", f"统计期间格式不符 yyyy-mm / yyyy-Qn：{'、'.join(bad[:5])}"))
    return issues


# ---------------------------------------------------------------- 主键校验

def key_norm(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return f"{v:.10f}".rstrip("0").rstrip(".")
    s = INVISIBLE_RE.sub("", str(v))
    s = re.sub(r"\s+", " ", s).strip()
    return s


def pk_issues(header: list[str], stats: list[ColStat], pk_names: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    idx: list[tuple[str, int]] = []
    for name in pk_names:
        if name in header:
            idx.append((name, header.index(name)))
        else:
            out.append(("ERROR", f"主键列 {name} 不存在"))
    if len(idx) != len(pk_names) or not idx:
        return out

    n = min(len(stats[j].values) for _, j in idx)
    empties = {name: 0 for name, _ in idx}
    strict = collections.Counter()
    folded = collections.Counter()

    for i in range(n):
        raw = tuple(stats[j].values[i] for _, j in idx)
        for (name, _), v in zip(idx, raw):
            if v is None or str(v).strip() == "":
                empties[name] += 1
        strict[tuple(key_norm(v) for v in raw)] += 1
        folded[tuple(key_norm(v).lower() for v in raw)] += 1

    dups = sum(c - 1 for c in strict.values() if c > 1)
    for name, cnt in empties.items():
        if cnt:
            out.append(("ERROR", f"主键列 {name} 空值 {cnt} 个"))
    if dups:
        examples = [k for k, c in strict.items() if c > 1][:3]
        out.append(("ERROR", f"主键重复 {dups} 行，示例：{examples}"))
    else:
        near = {k: c for k, c in folded.items() if c > 1}
        if near:
            examples = list(near)[:3]
            out.append(("WARN", f"仅大小写不同的疑似重复 {len(near)} 组，请确认编码是否区分大小写：{examples}"))
    if not out:
        out.append(("OK", f"主键 {'+'.join(pk_names)} 无空值、无重复"))
    return out


# ---------------------------------------------------------------- 单文件报告

def check_file(path: pathlib.Path, fields: dict[str, FieldSpec], args) -> tuple[int, int]:
    import openpyxl

    print(f"# 校验报告：{path.name}")
    print()
    wb = openpyxl.load_workbook(path, data_only=True)
    nsheets = len(wb.sheetnames)
    ws = wb[wb.sheetnames[0]]
    header, stats, nrows, inner_blanks = read_sheet(ws, args.sample)

    print("## 结构")
    print()
    print(f"- Sheet：{nsheets} 个")
    print(f"- 数据：{nrows} 行 × {len(header)} 列")
    if args.sample:
        print(f"- ⚠ 样本模式：仅扫描前 {args.sample} 行，主键与重复校验不完整")
    struct = structure_issues(ws, header, nsheets, inner_blanks)
    struct.extend(header_name_issues(ws, header))
    struct.extend(cross_formula_issues(path))
    if nrows == 0:
        struct.append(("WARN", "数据区为 0 行：仅完成结构校验，字段真实类型与主键唯一性尚未验证"))
    if not struct:
        print("- 合并单元格 / 隐藏行列 / 重复列名 / 空列名 / 空尾列 / 空行：无")
    for level, msg in struct:
        print(f"- **[{level}]** {msg}")

    print()
    print("## 字段与类型")
    print()
    print("| # | 字段名 | 字典类型 | 实际分布 | 显示格式 | 结论 |")
    print("|---|---|---|---|---|---|")
    all_issues: list[tuple[str, str, str]] = []
    for j, name in enumerate(header):
        if not name:
            continue
        spec, source = resolve_type(name, fields)
        issues = column_issues(name, spec, stats[j])
        status = "✘" if any(lv == "ERROR" for lv, _ in issues) else ("⚠" if issues else "✔")
        dist = "、".join(f"{k} {c}" for k, c in stats[j].counts.most_common() if c)
        expected_txt = spec.type if spec else "—"
        if source == "派生规则":
            expected_txt += "（派生）"
        fmt = stats[j].formats.most_common(1)[0][0] if stats[j].formats else "—"
        print(f"| {j + 1} | {name} | {expected_txt} | {dist} | {fmt} | {status} |")
        for lv, msg in issues:
            all_issues.append((lv, name, msg))

    print()
    print("## 问题清单")
    print()
    req = required_issues(header, args.detail)
    ana = analysis_table_issues(header, stats)
    pk = (pk_issues(header, stats, [p.strip() for p in args.pk.split(",") if p.strip()])
          if args.pk else [])

    if not all_issues and not req and not ana and not pk and not struct:
        print("无。")
    else:
        print("| 级别 | 字段 | 问题 |")
        print("|---|---|---|")
        for lv, msg in struct:
            print(f"| {lv} | — | {msg} |")
        for lv, name, msg in all_issues:
            print(f"| {lv} | {name} | {msg} |")
        for lv, msg in req:
            print(f"| {lv} | — | {msg} |")
        for lv, msg in ana:
            print(f"| {lv} | — | {msg} |")
        for lv, msg in pk:
            if lv != "OK":
                print(f"| {lv} | 主键 | {msg} |")

    if pk:
        print()
        print("## 主键")
        print()
        for _, msg in pk:
            print(f"- {msg}")

    err = (sum(1 for lv, _ in struct if lv == "ERROR")
           + sum(1 for lv, _, _ in all_issues if lv == "ERROR")
           + sum(1 for lv, _ in req if lv == "ERROR")
           + sum(1 for lv, _ in ana if lv == "ERROR")
           + sum(1 for lv, _ in pk if lv == "ERROR"))
    warn = (sum(1 for lv, _ in struct if lv == "WARN")
            + sum(1 for lv, _, _ in all_issues if lv == "WARN")
            + sum(1 for lv, _ in req if lv == "WARN")
            + sum(1 for lv, _ in ana if lv == "WARN")
            + sum(1 for lv, _ in pk if lv == "WARN"))
    print()
    print(f"**结论：{'不通过' if err else '通过'}**（ERROR {err}，WARN {warn}）")
    wb.close()
    return err, warn


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    default_dict = pathlib.Path(__file__).resolve().parent.parent / "references" / "field-dictionary.md"
    ap = argparse.ArgumentParser(description="按 table-naming-standard 校验 Excel 表结构与字段类型")
    ap.add_argument("files", nargs="+", help="待校验的 xlsx 文件")
    ap.add_argument("--dict", dest="dict_path", default=str(default_dict), help="字段字典路径")
    ap.add_argument("--pk", default="", help="主键列，逗号分隔，如 采购单号,明细行号")
    ap.add_argument("--sample", type=int, default=0, help="只扫描前 N 行数据，0=全部")
    ap.add_argument("--detail", action="store_true", help="明细表模式：额外检查 明细行号")
    ap.add_argument("--version", action="version", version=f"check_table.py {VERSION}")
    args = ap.parse_args()

    if args.sample < 0:
        print("--sample 不能为负数", file=sys.stderr)
        return 2
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("缺少依赖 openpyxl，请先执行：pip install openpyxl", file=sys.stderr)
        return 2

    dict_path = pathlib.Path(args.dict_path)
    if not dict_path.is_file():
        print(f"字典文件不存在：{dict_path}", file=sys.stderr)
        return 2
    try:
        fields = load_dictionary(dict_path)
    except Exception as exc:
        print(f"字典解析失败：{exc}", file=sys.stderr)
        return 2
    if not fields:
        print(f"字典解析失败（未读到任何字段）：{dict_path}", file=sys.stderr)
        return 2

    total_err = 0
    total_warn = 0
    for f in args.files:
        try:
            e, w = check_file(pathlib.Path(f), fields, args)
        except Exception as exc:
            print(f"# 校验报告：{pathlib.Path(f).name}")
            print()
            print(f"- **[ERROR]** 文件无法读取或解析：{exc}")
            print()
            e, w = 1, 0
        total_err += e
        total_warn += w
        print()

    if len(args.files) > 1:
        print(f"**汇总：{len(args.files)} 个文件，ERROR {total_err}，WARN {total_warn}**")
    return 1 if total_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
