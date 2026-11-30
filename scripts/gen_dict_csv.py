#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""table-naming-standard 字典结构化导出器 v1.7.0

把两份人工维护的 md 合并成一份机器可读的 CSV，供 gen_ddl.py 等下游使用：
  references/field-dictionary.md  → 类型、格式/规则、枚举、必填标记
  references/physical-naming.md   → 英文物理名

md 仍是唯一人工维护源；CSV 每次重新生成，不手改，避免两处漂移。

用法：
    python gen_dict_csv.py [--out references/field-dictionary.csv] [--check]

--check 只校验不写文件：有字段缺物理名或 CSV 与 md 不一致时退出码 1。
"""

from __future__ import annotations

import argparse
import csv
import io
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import check_table as ct  # noqa: E402

VERSION = "1.7.0"

REQUIRED_MARK = ("★", "●")


def parse_physical(path: pathlib.Path) -> tuple[dict[str, str], list[set[str]]]:
    """从 physical-naming.md 第四节解析 中文名 → 物理名。

    返回映射与“同一行同义名分组”；同组共用一个物理名是允许的，
    不同组占用同一物理名则视为冲突。
    """
    text = path.read_text(encoding="utf-8")
    if "## 四、中英对照表" not in text:
        return {}, []
    body = text.split("## 四、中英对照表")[1].split("## 五、")[0]
    out: dict[str, str] = {}
    groups: list[set[str]] = []
    for line in body.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        cn_raw = cells[0].strip("`")
        if cn_raw == "中文标准名" or set(cn_raw) <= set("-: "):
            continue
        tokens = re.findall(r"`([a-z0-9_]+)`", cells[1])
        if not tokens:
            continue
        first, extras = tokens[0], tokens[1:]
        tail = re.search(r"_\d+$", first)
        if tail and extras and all(e.startswith("_") for e in extras):
            base = first[: tail.start()]
            phys_list = [first] + [base + e for e in extras]
        else:
            phys_list = [first]

        parts = [p.strip().strip("`").strip() for p in re.split(r"\s*/\s*", cn_raw)]
        if len(parts) > 1 and re.match(r"^第1次", parts[0]):
            suffix = parts[0][3:]
            parts = [f"第{m.group(1)}次{suffix}" if (m := re.fullmatch(r"第(\d+)次", p)) else p
                     for p in parts]

        row_group: set[str] = set()
        for i, p in enumerate(parts):
            if not p:
                continue
            target = phys_list[i] if i < len(phys_list) else phys_list[-1]
            if p in out and out[p] != target:
                raise ValueError(f"中文名 {p} 同时映射到 {out[p]} 与 {target}")
            out[p] = target
            row_group.add(p)
        if row_group:
            groups.append(row_group)
    return out, groups


def parse_detail(path: pathlib.Path) -> dict[str, dict]:
    """从 field-dictionary.md 提取格式/规则、必填标记、说明。"""
    detail: dict[str, dict] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[1] not in ct.TYPE_NAMES:
            continue
        raw = cells[0]
        required = "Y" if any(mk in raw for mk in REQUIRED_MARK) else ""
        name = raw.lstrip("★●").strip()
        if not name:
            continue
        rule = cells[2] if len(cells) > 2 else ""
        note = cells[3] if len(cells) > 3 else ""
        for part in name.split("/"):
            part = part.strip()
            if part and part not in detail:
                detail[part] = {"rule": rule, "required": required, "note": note}
    return detail


def parse_precision(rule: str, physical: str) -> str:
    """从格式/规则或物理名后缀推断小数位。"""
    m = re.search(r"(\d+)\s*位小数", rule)
    if m:
        return m.group(1)
    if physical.endswith("_amt"):
        return "2"
    if physical.endswith("_rate"):
        return "4"
    if physical.endswith("_pp"):
        return "2"
    if physical.endswith("_price"):
        return "4"
    return ""


def build(dict_md: pathlib.Path, phys_md: pathlib.Path):
    fields = ct.load_dictionary(dict_md)
    phys, groups = parse_physical(phys_md)
    detail = parse_detail(dict_md)

    rows, missing = [], []
    for cn, spec in fields.items():
        ph = phys.get(cn, "")
        if not ph:
            missing.append(cn)
        d = detail.get(cn, {})
        enum = "/".join(sorted(spec.enum)) if spec.enum else ""
        rows.append({
            "标准中文名": cn,
            "英文物理名": ph,
            "类型": spec.type,
            "小数位": parse_precision(d.get("rule", ""), ph),
            "枚举": enum,
            "枚举开放": "Y" if spec.enum_open else "",
            "必填": d.get("required", ""),
            "格式规则": d.get("rule", ""),
            "说明": d.get("note", ""),
        })
    return rows, missing, phys, fields, groups


def serialize(rows: list[dict]) -> str:
    """生成唯一、确定性的 CSV 文本，供写文件与 --check 共用。"""
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    base = pathlib.Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description="把 field-dictionary.md + physical-naming.md 合并为结构化 CSV")
    ap.add_argument("--dict", default=str(base / "references" / "field-dictionary.md"))
    ap.add_argument("--physical", default=str(base / "references" / "physical-naming.md"))
    ap.add_argument("--out", default=str(base / "references" / "field-dictionary.csv"))
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    ap.add_argument("--version", action="version", version=f"gen_dict_csv.py {VERSION}")
    args = ap.parse_args()

    dict_md = pathlib.Path(args.dict)
    phys_md = pathlib.Path(args.physical)
    for p in (dict_md, phys_md):
        if not p.is_file():
            print(f"文件不存在：{p}", file=sys.stderr)
            return 2

    try:
        rows, missing, phys, fields, groups = build(dict_md, phys_md)
    except ValueError as exc:
        print(f"物理名映射冲突：{exc}", file=sys.stderr)
        return 2
    if not rows:
        print("字典解析失败：未读到任何字段", file=sys.stderr)
        return 2

    orphan = [k for k in phys if k not in fields and not k.startswith("第")]
    owners: dict[str, str] = {}
    duplicate_phys: list[str] = []
    for row in rows:
        ph, cn = row["英文物理名"], row["标准中文名"]
        if not ph:
            continue
        if ph in owners and owners[ph] != cn:
            same_group = any(owners[ph] in g and cn in g for g in groups)
            if not same_group:
                duplicate_phys.append(f"{ph}：{owners[ph]} / {cn}")
        elif ph not in owners:
            owners[ph] = cn

    print(f"# 字典结构化导出 v{VERSION}")
    print()
    print(f"- 字段总数：{len(rows)}")
    print(f"- 已配物理名：{len(rows) - len(missing)}")
    print(f"- 缺物理名：{len(missing)}")
    if missing:
        for m in missing:
            print(f"  - {m}")
    if orphan:
        print(f"- 物理名表中存在、字典中没有的条目：{len(orphan)}（可能是简写或废弃，请确认）")
        for o in orphan[:10]:
            print(f"  - {o}")

    if duplicate_phys:
        print(f"- 物理名重复映射：{len(duplicate_phys)} 个")
        for d in duplicate_phys[:10]:
            print(f"  - {d}")

    out = pathlib.Path(args.out)
    if args.check:
        stale = False
        if not out.is_file():
            print(f"- CSV 不存在：{out}")
            stale = True
        else:
            expected = serialize(rows)
            actual = out.read_bytes().decode("utf-8-sig")
            stale = actual != expected
            print(f"- CSV 与 md 源文件一致：{'否，需重新生成' if stale else '是'}")
        ok = not missing and not duplicate_phys and not stale
        print()
        print(f"**校验：{'通过' if ok else '不通过'}**")
        return 0 if ok else 1

    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        f.write(serialize(rows))
    print()
    print(f"已写入：{out}（{len(rows)} 行）")
    return 0 if not missing and not duplicate_phys else 1


if __name__ == "__main__":
    raise SystemExit(main())
