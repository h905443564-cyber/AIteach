#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
自动化测试用例构建器：把题库 / 评测包转换为可执行用例集。

输入模式：
  1) evalpack（默认）：读 05-评测包 的 eval_questions.jsonl + eval_answer_key.jsonl
  2) table：读 CSV / Markdown 表格，按列名映射
  3) json：读任意含 questions[] 的 JSON / JSONL

输出：
  02-测试用例/caseset-<name>-v<ver>.jsonl              可执行用例（不含答案）
  02-测试用例/caseset-<name>-v<ver>.answer_key.jsonl   答案键（判分侧专用）

用法：
  py -3 e2e_build_cases.py --questions ...\eval_questions.jsonl --answer-key ...\eval_answer_key.jsonl ^
      --out caseset.jsonl --key-out caseset.answer_key.jsonl
  py -3 e2e_build_cases.py --format table --input 题库.csv --out caseset.jsonl --key-out key.jsonl
  py -3 e2e_build_cases.py --questions xx.jsonl --answer-key k.jsonl --validate-only

表格模式列名（大小写不敏感，命中任一即可）：
  question_id | 题号 | 编号
  dimension_l1 | 一级维度 | 维度
  dimension_l2 | 二级维度
  question | 题干 | 题目
  context | 场景 | 上下文
  standard_answer | 标准答案 | 参考答案
  rubric | 采分点
  difficulty | 难度
  question_type | 题型
  expect_platform | 期望平台
  expect_fields | 期望字段

表格模式采分点列格式（多条用 ;; 分隔，单条内用 | 分段）：
  分值|要点描述[|must][|等价表述A/等价表述B]
  例：40|指出平台定位为综合运营管理系统|must|第三方支付机构的运营管理系统/统一工作台
"""

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, OrderedDict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

DIM_L1 = ("A", "B", "C", "D")
COLUMN_ALIASES = {
    "question_id": ("question_id", "题号", "编号", "id"),
    "dimension_l1": ("dimension_l1", "一级维度", "维度"),
    "dimension_l2": ("dimension_l2", "二级维度"),
    "question": ("question", "题干", "题目", "问题"),
    "context": ("context", "场景", "上下文", "背景"),
    "standard_answer": ("standard_answer", "标准答案", "参考答案", "答案"),
    "rubric": ("rubric", "采分点", "评分点"),
    "difficulty": ("difficulty", "难度"),
    "question_type": ("question_type", "题型"),
    "expect_platform": ("expect_platform", "期望平台", "业务系统"),
    "expect_fields": ("expect_fields", "期望字段", "校验字段"),
}
RUBRIC_SPLIT = ";;"


def die(msg):
    raise SystemExit("[错误] " + msg)


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fp:
        for line in fp:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def read_json_container(path):
    with open(path, "r", encoding="utf-8-sig") as fp:
        data = json.load(fp)
    if isinstance(data, dict):
        return data.get("questions", [])
    return data


def read_table(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig", newline="") as fp:
            return [dict(r) for r in csv.DictReader(fp)]
    if ext in (".md", ".markdown"):
        text = open(path, "r", encoding="utf-8-sig").read()
        lines = [ln.strip() for ln in text.splitlines()]
        header = None
        rows = []
        for ln in lines:
            if not ln.startswith("|"):
                continue
            cells = [c.strip() for c in ln.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if header is None:
                header = cells
                continue
            rows.append(dict(zip(header, cells)))
        return rows
    die("不支持的表格格式：%s（仅支持 .csv / .md）" % ext)


def resolve_col(row, key):
    for alias in COLUMN_ALIASES[key]:
        if alias in row and str(row[alias]).strip():
            return str(row[alias]).strip()
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for alias in COLUMN_ALIASES[key]:
        if alias.lower() in lowered and str(lowered[alias.lower()]).strip():
            return str(lowered[alias.lower()]).strip()
    return ""


def parse_rubric_cell(cell):
    items = []
    for idx, seg in enumerate([s for s in cell.split(RUBRIC_SPLIT) if s.strip()], 1):
        parts = [p.strip() for p in seg.split("|")]
        points = float(parts[0]) if parts and re.match(r"^[\d.]+$", parts[0]) else 0.0
        point = parts[1] if len(parts) > 1 else parts[0]
        must = False
        variants = []
        if len(parts) > 2:
            third = parts[2]
            if third.lower() in ("must", "true", "1", "必", "必答", "是"):
                must = True
            else:
                variants = [v.strip() for v in third.split("/") if v.strip()]
        if len(parts) > 3:
            variants = [v.strip() for v in parts[3].split("/") if v.strip()]
        items.append({
            "point_id": "P%d" % idx,
            "point": point,
            "points": points,
            "must_have": must,
            "acceptable_variants": variants,
        })
    return items


def table_to_questions(rows):
    questions, answers = [], []
    for i, row in enumerate(rows, 1):
        qid = resolve_col(row, "question_id") or "Q-%03d" % i
        question = resolve_col(row, "question")
        if not question:
            continue
        rubric = parse_rubric_cell(resolve_col(row, "rubric"))
        questions.append({
            "question_id": qid,
            "dimension_l1": resolve_col(row, "dimension_l1") or "B",
            "dimension_l2": resolve_col(row, "dimension_l2") or "",
            "question_type": resolve_col(row, "question_type") or "short_answer",
            "difficulty": resolve_col(row, "difficulty") or "basic",
            "context": resolve_col(row, "context"),
            "question": question,
            "set_membership": "dev",
        })
        answers.append({
            "question_id": qid,
            "dimension_l1": resolve_col(row, "dimension_l1") or "B",
            "dimension_l2": resolve_col(row, "dimension_l2") or "",
            "standard_answer": resolve_col(row, "standard_answer"),
            "rubric": rubric,
            "scoring": {"scale": "points_100", "method": "rubric_hit",
                        "partial_credit": True, "must_have_cap": 60},
            "knowledge_ids": [],
            "question_weight": 1,
            "red_line": False,
        })
    return questions, answers


def load_sources(args):
    if args.format == "table":
        rows = read_table(args.input)
        return table_to_questions(rows)
    if args.format == "json":
        questions = read_jsonl(args.input) if args.input.endswith(".jsonl") else read_json_container(args.input)
        key_map = {}
        if args.answer_key:
            key_rows = read_jsonl(args.answer_key)
            key_map = {r.get("question_id"): r for r in key_rows}
        answers = []
        for q in questions:
            answers.append(key_map.get(q.get("question_id"), {
                "question_id": q.get("question_id"),
                "dimension_l1": q.get("dimension_l1", ""),
                "dimension_l2": q.get("dimension_l2", ""),
                "standard_answer": q.get("standard_answer", ""),
                "rubric": q.get("rubric", []),
                "question_weight": q.get("question_weight", 1),
                "red_line": q.get("red_line", False),
            }))
        return questions, answers
    if not (args.questions and args.answer_key):
        die("evalpack 模式需要同时提供 --questions 与 --answer-key")
    return read_jsonl(args.questions), read_jsonl(args.answer_key)


def validate(questions, answers, allow_not_100):
    errors, warns = [], []
    key_map = {a.get("question_id"): a for a in answers}

    id_counts = Counter(q.get("question_id") for q in questions)
    for qid, n in id_counts.items():
        if n > 1:
            errors.append("题目 ID 重复：%s ×%d" % (qid, n))

    for q in questions:
        qid = q.get("question_id")
        a = key_map.get(qid)
        if not a:
            errors.append("%s：缺少答案键" % qid)
            continue
        rubric = a.get("rubric") or []
        if not rubric:
            errors.append("%s：采分点为空" % qid)
            continue
        total = sum(float(r.get("points", 0)) for r in rubric)
        if abs(total - 100.0) > 0.001:
            msg = "%s：采分点合计 %.1f ≠ 100" % (qid, total)
            (warns if allow_not_100 else errors).append(msg)
        if not any(r.get("must_have") for r in rubric):
            warns.append("%s：无 must_have 必答点（无法封顶保护）" % qid)
        if not (a.get("standard_answer") or "").strip():
            warns.append("%s：标准答案为空" % qid)
        if q.get("dimension_l1") not in DIM_L1:
            warns.append("%s：一级维度 %s 不在 A/B/C/D" % (qid, q.get("dimension_l1")))

    l2 = Counter((q.get("dimension_l1"), q.get("dimension_l2")) for q in questions)
    for (l1, l2c), n in sorted(l2.items(), key=lambda x: str(x[0])):
        if not l2c:
            warns.append("存在未标注二级维度的题目（%d 题）" % n)
        elif n < 3:
            warns.append("二级维度 %s：题量 %d < 3，样本不足" % (l2c, n))
    return errors, warns


def build_case(q, driver, platform_default, seq):
    ctx = (q.get("context") or "").strip()
    return OrderedDict([
        ("case_id", q.get("question_id")),
        ("driver", driver),
        ("seq", seq),
        ("platform_hint", q.get("expect_platform") or platform_default),
        ("context", ctx),
        ("question", q.get("question", "").strip()),
        ("dimension_l1", q.get("dimension_l1", "")),
        ("dimension_l2", q.get("dimension_l2", "")),
        ("difficulty", q.get("difficulty", "basic")),
        ("question_type", q.get("question_type", "short_answer")),
        ("set_membership", q.get("set_membership", "dev")),
        ("expect", {
            "expect_platform": q.get("expect_platform", ""),
            "expect_fields": q.get("expect_fields", []) or [],
            "must_not_contain": [],
        }),
        ("params", q.get("params", {}) or {}),
        ("repeat", int(q.get("repeat", 1) or 1)),
    ])


def main():
    ap = argparse.ArgumentParser(description="自动化测试用例构建器")
    ap.add_argument("--format", choices=["evalpack", "table", "json"], default="evalpack")
    ap.add_argument("--input", help="table / json 模式的输入文件")
    ap.add_argument("--questions", help="evalpack 模式的题面 jsonl")
    ap.add_argument("--answer-key", help="evalpack 模式的答案键 jsonl")
    ap.add_argument("--out", required=True, help="输出用例集 jsonl")
    ap.add_argument("--key-out", help="输出答案键 jsonl（默认与用例集同名 .answer_key.jsonl）")
    ap.add_argument("--driver", choices=["zdx_api", "ui"], default="zdx_api")
    ap.add_argument("--platform", default="", help="全局 platform_hint，如 收付通(SFT)")
    ap.add_argument("--only-set", help="只保留指定基准集：frozen,holdout,dev（逗号分隔）")
    ap.add_argument("--only-dimension", help="只保留指定一级维度，如 B,C")
    ap.add_argument("--limit", type=int, help="最多保留条数")
    ap.add_argument("--allow-rubric-not-100", action="store_true", help="采分点合计≠100 时降级为警告")
    ap.add_argument("--validate-only", action="store_true", help="只校验不落盘")
    args = ap.parse_args()

    questions, answers = load_sources(args)

    if args.only_set:
        keep = set(s.strip() for s in args.only_set.split(","))
        questions = [q for q in questions if q.get("set_membership", "dev") in keep]
        answers = [a for a in answers if a.get("question_id") in {q.get("question_id") for q in questions}]
    if args.only_dimension:
        keep = set(s.strip().upper() for s in args.only_dimension.split(","))
        questions = [q for q in questions if q.get("dimension_l1") in keep]
        ids = {q.get("question_id") for q in questions}
        answers = [a for a in answers if a.get("question_id") in ids]
    if args.limit:
        questions = questions[:args.limit]
        ids = {q.get("question_id") for q in questions}
        answers = [a for a in answers if a.get("question_id") in ids]

    errors, warns = validate(questions, answers, args.allow_rubric_not_100)

    print("[概览] 题目 %d 条，答案键 %d 条" % (len(questions), len(answers)))
    dim_counter = Counter(q.get("dimension_l1") for q in questions)
    for d in DIM_L1:
        print("       一级维度 %s：%d 题" % (d, dim_counter.get(d, 0)))
    l2_counter = Counter("%s%s" % (q.get("dimension_l1", ""), q.get("dimension_l2", "")) for q in questions)
    print("       二级维度分布：" + "、".join("%s=%d" % kv for kv in sorted(l2_counter.items())))
    for w in warns:
        print("[警告] " + w)
    for e in errors:
        print("[错误] " + e)
    if errors:
        die("校验未通过（%d 项错误），未生成用例集" % len(errors))
    if args.validate_only:
        print("[完成] 仅校验，通过。")
        return

    cases = [build_case(q, args.driver, args.platform, i) for i, q in enumerate(questions, 1)]
    key_out = args.key_out or (os.path.splitext(args.out)[0] + ".answer_key.jsonl")
    for path in (args.out, key_out):
        d = os.path.dirname(os.path.abspath(path))
        if d:
            os.makedirs(d, exist_ok=True)

    with open(args.out, "w", encoding="utf-8") as fp:
        for c in cases:
            fp.write(json.dumps(c, ensure_ascii=False) + "\n")
    id_order = {c["case_id"]: i for i, c in enumerate(cases)}
    answers.sort(key=lambda a: id_order.get(a.get("question_id"), 1 << 30))
    with open(key_out, "w", encoding="utf-8") as fp:
        for a in answers:
            fp.write(json.dumps(a, ensure_ascii=False) + "\n")

    print("[完成] 用例集：%s（%d 条）" % (args.out, len(cases)))
    print("[完成] 答案键：%s（%d 条，判分侧专用，不参与执行）" % (key_out, len(answers)))


if __name__ == "__main__":
    main()
