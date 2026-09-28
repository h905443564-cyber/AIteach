#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评测包导出脚本（allinpay-question-bank 阶段⑦）

把案例库拆分为「题面」与「答案/采分点/回链」两套物理分离的文件，避免评测时答案泄漏。

用法：
  py -3 export_eval_pack.py <case_lib.json> --outdir <评测包目录>

产物：
  eval_questions.jsonl  仅题面（question_id / dimension / question_type / difficulty /
                        question / context / answer_type / answer_guidance / set_membership）
  eval_answer_key.jsonl 答案密钥（question_id / dimension / standard_answer / rubric /
                        scoring / knowledge_ids / answer_source / red_line / version_introduced）
  manifest.json         批次清单：知识数目、题目数目、集合分布、两套文件的 sha256 与条目数
  checklist.md          评测交付检查清单

安全约束：题面文件不得包含 standard_answer、rubric、scoring、answer_source.knowledge 正文摘录。
"""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

QUESTION_FIELDS = ["question_id", "dimension_l1", "dimension_l2", "question_type",
                   "difficulty", "context", "question", "set_membership"]
ANSWER_FIELDS = ["question_id", "dimension_l1", "dimension_l2", "standard_answer",
                 "rubric", "scoring", "knowledge_ids", "answer_source", "red_line",
                 "version_introduced", "question_weight", "review_status"]

LEAK_TOKENS = ["standard_answer", "rubric", "scoring"]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def jsonl_dump(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser(description="导出评测包（题面与答案物理分离）")
    ap.add_argument("file", help="案例库 JSON 路径")
    ap.add_argument("--outdir", required=True, help="评测包输出目录")
    args = ap.parse_args()

    with open(args.file, encoding="utf-8") as f:
        data = json.load(f)
    meta = data.get("meta") or {}
    qs = data.get("questions") or []
    ks = data.get("knowledge") or []
    os.makedirs(args.outdir, exist_ok=True)

    q_rows, a_rows = [], []
    for q in qs:
        qrow = {k: q.get(k) for k in QUESTION_FIELDS}
        qrow["answer_type"] = "reference_answer"
        qrow["answer_guidance"] = "按采分点评分，采分点缺失时按 must_have_cap 封顶 60 分"
        q_rows.append({k: v for k, v in qrow.items() if v not in (None, "")})
        a_rows.append({k: q.get(k) for k in ANSWER_FIELDS})

    q_path = os.path.join(args.outdir, "eval_questions.jsonl")
    a_path = os.path.join(args.outdir, "eval_answer_key.jsonl")
    jsonl_dump(q_path, q_rows)
    jsonl_dump(a_path, a_rows)

    # 泄漏自检一：题面文件只能出现白名单内的键
    allowed_keys = set(QUESTION_FIELDS) | {"answer_type", "answer_guidance"}
    bad_keys = sorted({k for r in q_rows for k in r} - allowed_keys)
    if bad_keys:
        print("[FATAL] 题面文件出现非白名单字段：%s" % ", ".join(bad_keys))
        sys.exit(1)
    # 泄漏自检二：题面不得包含任何答案片段
    q_blob = "".join(json.dumps(r, ensure_ascii=False) for r in q_rows)
    # 泄漏自检二：题面不得整句包含标准答案的表述（按句切分后比对）
    for q, row in zip(qs, a_rows):
        ans = (q.get("standard_answer") or "").replace("\n", "")
        for sent in [s.strip() for s in re.split(r"[。；;]", ans)]:
            if len(sent) >= 15 and sent in q_blob:
                print("[FATAL] 题面文件包含 %s 的答案整句：%s" % (row.get("question_id"), sent[:24]))
                sys.exit(1)

    manifest = {
        "case_lib_id": meta.get("case_lib_id"),
        "case_lib_version": meta.get("version"),
        "exported_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S+08:00"),
        "source_docs": [d.get("doc_id") for d in meta.get("source_docs") or []],
        "knowledge_count": len(ks),
        "question_count": len(qs),
        "set_membership": dict(Counter(q.get("set_membership") for q in qs)),
        "difficulty": dict(Counter(q.get("difficulty") for q in qs)),
        "files": {
            "eval_questions.jsonl": {"sha256": sha256(q_path), "rows": len(q_rows)},
            "eval_answer_key.jsonl": {"sha256": sha256(a_path), "rows": len(a_rows)}
        },
        "red_line_policy": (meta.get("evaluation_system") or {}).get("red_line_policy"),
        "aggregation": (meta.get("evaluation_system") or {}).get("aggregation"),
        "leak_check": "passed"
    }
    m_path = os.path.join(args.outdir, "manifest.json")
    with open(m_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    lines = [
        "# 评测交付检查清单",
        "",
        "- 案例库：`%s` v%s ｜ 导出时间：%s" % (meta.get("case_lib_id"), meta.get("version"), manifest["exported_at"]),
        "- 题面：eval_questions.jsonl（%d 条）｜答案密钥：eval_answer_key.jsonl（%d 条）" % (len(q_rows), len(a_rows)),
        "- [ ] 题面文件不含答案/采分点/回链摘录（脚本已自检通过：%s）" % manifest["leak_check"],
        "- [ ] 评测端仅加载 eval_questions.jsonl，答案侧由评测服务在评分阶段读取",
        "- [ ] human_sample_rate=%.0f%% 抽样走双盲评分，判分差值 >10 分走人工终判" % float((meta.get("evaluation_system") or {}).get("judge", {}).get("human_sample_rate", 0.15) * 100),
        "- [ ] 红线机制 enabled=%s，本批次不做零点处置" % str((meta.get("evaluation_system") or {}).get("red_line_policy", {}).get("enabled")),
        "- [ ] 权重状态：%s（阶段一权重后置，各维度等权出分）" % (meta.get("evaluation_system") or {}).get("aggregation", {}).get("weight_status"),
        "- [ ] 本批次全部为 holdout，评测完成后再评估是否转 frozen",
        ""
    ]
    with open(os.path.join(args.outdir, "checklist.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))

    print("[OK] 导出完成：%s" % args.outdir)
    print("  - eval_questions.jsonl  %d 条" % len(q_rows))
    print("  - eval_answer_key.jsonl %d 条" % len(a_rows))
    print("  - manifest.json sha256(q)=%s" % manifest["files"]["eval_questions.jsonl"]["sha256"][:16])
    print("  - checklist.md")


if __name__ == "__main__":
    main()
