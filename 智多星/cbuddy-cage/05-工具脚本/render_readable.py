#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库可读版导出脚本（allinpay-question-bank 阶段⑦）

用法：
  py -3 render_readable.py <case_lib.json> -o <可读版.md>

输出包含：批次概览、知识条目清单（含回链）、题目与标准答案/采分点（含回链与审阅备注）。
"""
import argparse
import json
import os
from collections import Counter

TYPE_LABEL = {"short_answer": "简答", "scenario": "场景", "decision": "判断决策",
              "tool_use": "工具调用", "multi-step": "多步", "choice": "选择"}
DIFF_LABEL = {"basic": "基础", "intermediate": "中阶", "advanced": "高阶"}
LEVEL_LABEL = {"core": "核心", "regular": "常规", "edge": "边缘"}


def main():
    ap = argparse.ArgumentParser(description="导出案例库可读版 Markdown")
    ap.add_argument("file", help="案例库 JSON 路径")
    ap.add_argument("-o", "--out", required=True, help="输出 Markdown 路径")
    args = ap.parse_args()

    with open(args.file, encoding="utf-8") as f:
        d = json.load(f)
    meta, ks, qs = d.get("meta") or {}, d.get("knowledge") or [], d.get("questions") or []
    es = meta.get("evaluation_system") or {}
    dims = {x.get("code"): x.get("name") for x in es.get("dimensions") or []}

    L = []
    L.append("# %s" % meta.get("case_lib_name", "标准答案案例库"))
    L.append("")
    L.append("> case_lib_id：`%s` ｜ version：`%s` ｜ 领域：`%s`" % (
        meta.get("case_lib_id"), meta.get("version"), meta.get("domain")))
    L.append("> 资料来源：" + "、".join("`%s`（%s，%s）" % (s.get("doc_id"), s.get("version", "-"), s.get("trust_level", "-"))
                                    for s in meta.get("source_docs") or []))
    agg = es.get("aggregation") or {}
    rl = es.get("red_line_policy") or {}
    L.append("> 评测口径：权重状态 `%s`（%s）；红线机制 enabled=%s；基准集 holdout_ratio=%s" % (
        agg.get("weight_status"), agg.get("stage"), rl.get("enabled"),
        (meta.get("benchmark") or {}).get("holdout_ratio")))
    L.append("")
    L.append("## 一、批次概览")
    L.append("")
    dc = Counter(q.get("difficulty") for q in qs)
    L.append("| 指标 | 数值 |")
    L.append("|---|---|")
    L.append("| 知识条目 | %d（core %d / regular %d / edge %d） |" % (
        len(ks), sum(1 for k in ks if k.get("level") == "core"),
        sum(1 for k in ks if k.get("level") == "regular"),
        sum(1 for k in ks if k.get("level") == "edge")))
    L.append("| 题目总数 | %d（基础 %d / 中阶 %d / 高阶 %d，高阶占比 %.1f%%） |" % (
        len(qs), dc.get("basic", 0), dc.get("intermediate", 0), dc.get("advanced", 0),
        dc.get("advanced", 0) * 100.0 / (len(qs) or 1)))
    L.append("| 题型 | " + "、".join("%s %d" % (TYPE_LABEL.get(k, k), v)
                                for k, v in Counter(q.get("question_type") for q in qs).most_common()) + " |")
    L.append("| 二级维度 | " + "、".join("%s(%s) %d" % (k, dims.get(k, ""), v)
                                   for k, v in Counter(q.get("dimension_l2") for q in qs).most_common()) + " |")
    L.append("")

    used = {}
    for q in qs:
        for kid in q.get("knowledge_ids") or []:
            used.setdefault(kid, []).append(q.get("question_id"))

    L.append("## 二、知识条目清单")
    L.append("")
    L.append("| ID | 标题 | 级别 | 维度 | 回链 | 出题 |")
    L.append("|---|---|---|---|---|---|")
    for k in ks:
        src = k.get("source") or {}
        L.append("| `%s` | %s | %s | %s/%s | %s › %s | %s |" % (
            k.get("knowledge_id"), k.get("title"), LEVEL_LABEL.get(k.get("level"), "-"),
            k.get("dimension_l1"), k.get("dimension_l2"),
            src.get("chapter", "-"), src.get("block_id", "-"),
            "、".join(used.get(k.get("knowledge_id"), ["—"]))))
    L.append("")

    L.append("## 三、题目 / 标准答案 / 采分点")
    L.append("")
    for i, q in enumerate(qs, 1):
        src = q.get("answer_source") or {}
        L.append("### Q%02d `%s` ｜ %s ｜ %s ｜ %s/%s" % (
            i, q.get("question_id"), TYPE_LABEL.get(q.get("question_type"), "-"),
            DIFF_LABEL.get(q.get("difficulty"), "-"), q.get("dimension_l1"), q.get("dimension_l2")))
        L.append("")
        L.append("- 关联知识点：" + "、".join("`%s`" % x for x in (q.get("knowledge_ids") or [])))
        L.append("- 集合：`%s` ｜ 权重：%s ｜ 红线：%s ｜ 引入版本：`%s`" % (
            q.get("set_membership"), q.get("question_weight"), q.get("red_line"), q.get("version_introduced")))
        if q.get("context"):
            L.append("")
            L.append("**场景**：%s" % q["context"])
        L.append("")
        L.append("**题目**：%s" % q.get("question", "").strip())
        L.append("")
        L.append("**标准答案**：%s" % q.get("standard_answer", "").strip())
        L.append("")
        L.append("**采分点**（合计 100，must_have 缺失封顶 60）：")
        L.append("")
        L.append("| 点 | 内容 | 分值 | 必答 |")
        L.append("|---|---|---|---|")
        for p in q.get("rubric") or []:
            L.append("| %s | %s | %d | %s |" % (
                p.get("point_id"), p.get("point"), int(p.get("points", 0)),
                "是" if p.get("must_have") else "否"))
        L.append("")
        L.append("**回链**：`%s` ｜ %s ｜ %s" % (src.get("doc_id"), src.get("chapter"), src.get("block_id")))
        if src.get("snippet"):
            L.append("")
            L.append("> 原文摘录：%s" % src["snippet"])
        if q.get("notes_for_reviewer"):
            L.append("")
            L.append("> 审阅备注：%s" % q["notes_for_reviewer"])
        L.append("")

    L.append("## 四、待确认与边界口径")
    L.append("")
    L.append("- 核心功能模块数量：资料首页标注 11，功能详细说明实际列出 10 个章节，差异原因资料未说明，应答口径为「资料未规定」并转交文档维护方核实。")
    L.append("- 用户层角色清单（五类）与各模块「适用角色」表述不一致，资料未给出对映关系，题目考职责而非数量。")
    L.append("- 各模块标题旁的计数（如客户管理 35、交易管理 27）为功能点条目数，不作为可判知识点。")
    L.append("- 资料未规定具体限额数值、费率公式、审批时限、T+1 具体生成时点等量化参数，涉及即答「资料未规定」。")
    L.append("")

    out = args.out
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))
    print("[OK] 可读版已导出：%s（%d 行）" % (out, len(L)))


if __name__ == "__main__":
    main()
