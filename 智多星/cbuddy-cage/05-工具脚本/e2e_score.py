#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
评测判分辅助器：生成待判分包 + 汇总评分卡与评测报告。

子命令：
  prepare-review   把「题面 + 标准答案 + 采分点 + 智多星实际回答」拼成待判分 Markdown
  summarize        读取已回填的判分明细，计算评分卡并生成评测报告

用法：
  py -3 e2e_score.py prepare-review --records run-xxx/records.jsonl --cases caseset.jsonl ^
      --answer-key caseset.answer_key.jsonl
  py -3 e2e_score.py summarize --judge judge-run-xxx.jsonl --records run-xxx/records.jsonl ^
      --cases caseset.jsonl --baseline judge-run-yyy.jsonl

口径：
  题目得分 = Σ(命中采分点分值)；缺失任一 must_have → min(得分, must_have_cap=60)
  二级维度 = 加权均值；一级维度 = 其下有效二级均值；总分 = 一级维度等权均值（权重待定）
"""

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

DIM_L1_NAME = {
    "A": "公司基础认知",
    "B": "业务系统认知",
    "C": "合规安全认知",
    "D": "服务与交互专业度",
}
SCORABLE_STATUS = ("PASS", "WARN")


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fp:
        for line in fp:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def index_by(rows, key):
    return {r.get(key): r for r in rows}


def compose_prompt(case):
    ctx = (case.get("context") or "").strip()
    q = (case.get("question") or "").strip()
    return (ctx + "\n\n" + q).strip() if ctx else q


def cmd_prepare_review(args):
    records = read_jsonl(args.records)
    cases = index_by(read_jsonl(args.cases), "case_id")
    keys = index_by(read_jsonl(args.answer_key), "question_id")

    lines = ["# 待判分包 · %s" % os.path.basename(args.records),
             "",
             "> 判分侧专用：本文档含标准答案与采分点，**严禁回灌给被测系统**。",
             "> 逐题填写 `hits` 后写入 judge jsonl，字段口径见 90-过程文件/作业契约-自动化测试-v1.md。",
             ""]
    if args.filter_status:
        keep = set(s.strip() for s in args.filter_status.split(","))
        records = [r for r in records if r.get("status") in keep]
    if args.limit:
        records = records[:args.limit]

    for i, rec in enumerate(records, 1):
        cid = rec.get("case_id")
        case = cases.get(cid, {})
        key = keys.get(cid, {})
        rubric = key.get("rubric") or []
        lines.append("## %d. %s　[%s/%s %s %s]　执行 %s %.1fs"
                     % (i, cid, rec.get("dimension_l1", case.get("dimension_l1", "")),
                        case.get("dimension_l2", ""), case.get("difficulty", ""),
                        case.get("question_type", ""), rec.get("status"), rec.get("elapsed", 0)))
        lines.append("")
        if rec.get("status_reason"):
            lines.append("- 执行备注：%s" % rec["status_reason"])
        if rec.get("platform_expect") and rec.get("platform_matched") is False:
            lines.append("- **平台路由不符**：期望 %s，实际命中的是 %s"
                         % (rec["platform_expect"], "、".join(rec.get("platform_detected") or []) or "无"))
        lines.append("")
        lines.append("**题面**（发送给智多星的文本）")
        lines.append("")
        lines.append("> " + compose_prompt(case).replace("\n", "\n> ") if case else "> （用例集缺失该条）")
        lines.append("")
        lines.append("**实际回答**")
        lines.append("")
        lines.append("```")
        lines.append(rec.get("answer") or "（空）")
        lines.append("```")
        lines.append("")
        lines.append("**标准答案**（判分侧）")
        lines.append("")
        lines.append(key.get("standard_answer") or "（缺失）")
        lines.append("")
        lines.append("**采分点**（合计 %s 分）" % sum(float(r.get("points", 0)) for r in rubric))
        lines.append("")
        lines.append("| 编号 | 分值 | 必答 | 采分点 | 等价表述 | 命中 |")
        lines.append("|---|---|---|---|---|---|")
        for r in rubric:
            variants = " / ".join(r.get("acceptable_variants") or [])
            lines.append("| %s | %s | %s | %s | %s |   |"
                         % (r.get("point_id"), r.get("points"), "是" if r.get("must_have") else "",
                            str(r.get("point", "")).replace("|", "\\|"), variants.replace("|", "\\|")))
        lines.append("")
        if key.get("answer_source"):
            src = key["answer_source"]
            lines.append("- 来源回链：`%s` / %s / %s" % (src.get("doc_id", ""), src.get("chapter", ""), src.get("block_id", "")))
        lines.append("")

    out = args.out
    if not out:
        base = os.path.basename(args.records).replace("records.jsonl", "review") or "review"
        out = os.path.join(os.path.dirname(os.path.abspath(args.records)), "..", "..",
                           "05-报告与看板", base.rstrip(".jsonl") + ".md")
        out = os.path.normpath(out)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print("[完成] 待判分包：%s（%d 题）" % (out, len(records)))
    print("[下一步] 逐题判定 hits 后写入 judge jsonl，再运行 summarize 汇总。")


def effective_score(judge_row, key_row):
    hits = judge_row.get("hits") or []
    rubric_map = {}
    for r in (key_row or {}).get("rubric", []) or []:
        rubric_map[r.get("point_id")] = r
    raw = judge_row.get("raw_score")
    if raw is None:
        raw = sum(float(rubric_map.get(h.get("point_id"), {}).get("points", 0))
                  for h in hits if h.get("hit"))
    cap = judge_row.get("must_have_cap", 60)
    missing_must = False
    for r in rubric_map.values():
        if r.get("must_have"):
            hit = next((h for h in hits if h.get("point_id") == r.get("point_id") and h.get("hit")), None)
            if not hit:
                missing_must = True
                break
    score = min(float(raw), float(cap)) if missing_must else float(raw)
    return round(score, 2), round(float(raw), 2), missing_must


def percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * pct))))
    return round(ordered[idx], 2)


def grade_of(score):
    if score >= 90:
        return "优秀"
    if score >= 80:
        return "良好"
    if score >= 70:
        return "合格"
    return "不合格"


def cmd_summarize(args):
    judges = read_jsonl(args.judge)
    records = index_by(read_jsonl(args.records), "case_id")
    keys = index_by(read_jsonl(args.answer_key), "question_id") if args.answer_key else {}

    judged_ids = {j.get("case_id") for j in judges}
    exec_counts = Counter(r.get("status") for r in records.values())
    elapseds = [float(r.get("elapsed", 0)) for r in records.values()]

    per_case, l2_buckets, missed_points = {}, defaultdict(list), []
    for j in judges:
        cid = j.get("case_id")
        rec = records.get(cid, {})
        if rec.get("status") not in SCORABLE_STATUS:
            continue
        score, raw, missing_must = effective_score(j, keys.get(cid))
        l1 = j.get("dimension_l1") or rec.get("dimension_l1") or "?"
        l2 = j.get("dimension_l2") or "?"
        weight = float(j.get("question_weight", 1) or 1)
        per_case[cid] = {
            "dimension_l1": l1, "dimension_l2": l2, "score": score, "raw_score": raw,
            "missing_must": missing_must, "weight": weight, "judge": j.get("judge", "llm"),
        }
        l2_buckets[(l1, l2)].append((score, weight))
        for h in (j.get("hits") or []):
            if not h.get("hit"):
                pts = 0.0
                if keys.get(cid):
                    pts = next((float(r.get("points", 0))
                                for r in (keys[cid].get("rubric") or [])
                                if r.get("point_id") == h.get("point_id")), 0.0)
                missed_points.append({"case_id": cid, "dimension": "%s/%s" % (l1, l2),
                                      "point_id": h.get("point_id"), "points": pts,
                                      "reason": h.get("reason", "")})

    l2_scores, l1_buckets = {}, defaultdict(list)
    for (l1, l2), items in sorted(l2_buckets.items()):
        wsum = sum(w for _, w in items) or 1.0
        val = round(sum(s * w for s, w in items) / wsum, 2)
        enough = len(items) >= 3
        l2_scores[(l1, l2)] = {"score": val, "count": len(items), "enough": enough}
        if enough:
            l1_buckets[l1].append(val)

    l1_scores = {}
    for l1 in ("A", "B", "C", "D"):
        vals = l1_buckets.get(l1)
        l1_scores[l1] = {
            "score": round(sum(vals) / len(vals), 2) if vals else None,
            "dimension_name": DIM_L1_NAME.get(l1, l1),
            "valid_l2": len(vals or []),
            "covered": bool(vals),
        }
    valid_l1 = [v["score"] for v in l1_scores.values() if v["score"] is not None]
    total = round(sum(valid_l1) / len(valid_l1), 2) if valid_l1 else None

    card = {
        "judge_file": os.path.basename(args.judge),
        "execution": {
            "counts": dict(exec_counts),
            "executed": len(records),
            "judged": len(judged_ids),
            "scored": len(per_case),
            "avg_elapsed": round(sum(elapseds) / len(elapseds), 2) if elapseds else 0,
            "p95_elapsed": percentile(elapseds, 0.95),
        },
        "dimension_l1": l1_scores,
        "dimension_l2": {"%s%s" % k: v for k, v in sorted(l2_scores.items())},
        "total_score": total,
        "grade": grade_of(total) if total is not None else None,
        "aggregation": "等权（一级维度均值），权重待定",
        "red_line_policy": "未启用",
    }

    dist = {"<60": 0, "60-69": 0, "70-79": 0, "80-89": 0, "≥90": 0}
    for c in per_case.values():
        s = c["score"]
        if s < 60:
            dist["<60"] += 1
        elif s < 70:
            dist["60-69"] += 1
        elif s < 80:
            dist["70-79"] += 1
        elif s < 90:
            dist["80-89"] += 1
        else:
            dist["≥90"] += 1
    card["score_distribution"] = dist
    card["missed_top"] = sorted(missed_points, key=lambda x: -x["points"])[:10]
    card["run_id"] = (os.path.basename(args.judge)
                      .replace("judge-", "").replace(".jsonl", ""))

    card_path = args.scorecard or os.path.join(
        os.path.dirname(os.path.abspath(args.judge)), "评分卡-%s.json" % card["judge_file"].replace("judge-", "").replace(".jsonl", ""))
    os.makedirs(os.path.dirname(os.path.abspath(card_path)), exist_ok=True)
    with open(card_path, "w", encoding="utf-8") as fp:
        json.dump(card, fp, ensure_ascii=False, indent=2)
    print("[完成] 评分卡：%s" % card_path)

    # 报告
    lines = []
    lines.append("# 智多星 E2E 自动化评测报告")
    lines.append("")
    lines.append("> **口径提示**：总分为一级维度**等权临时口径，权重待定**；红线机制**未启用**。")
    lines.append("")
    lines.append("## 一、评测概况")
    lines.append("")
    lines.append("| 项 | 值 |")
    lines.append("|---|---|")
    lines.append("| 判分明细 | `%s` |" % os.path.basename(args.judge))
    lines.append("| 执行记录 | `%s` |" % os.path.basename(args.records))
    lines.append("| 执行用例 | %d |" % len(records))
    lines.append("| 已判分 | %d |" % len(judged_ids))
    lines.append("| 计入评分 | %d（仅 %s 状态） |" % (len(per_case), " / ".join(SCORABLE_STATUS)))
    lines.append("| 总分 / 等级 | %s / **%s** |" % (total if total is not None else "—",
                                                  card["grade"] or "—"))
    lines.append("")
    lines.append("## 二、执行健康度")
    lines.append("")
    lines.append("| PASS | WARN | FAIL | ERROR | 平均耗时(s) | P95耗时(s) |")
    lines.append("|---|---|---|---|---|---|")
    lines.append("| %d | %d | %d | %d | %.2f | %.2f |"
                 % (exec_counts["PASS"], exec_counts["WARN"], exec_counts["FAIL"], exec_counts["ERROR"],
                    card["execution"]["avg_elapsed"], card["execution"]["p95_elapsed"]))
    lines.append("")
    if exec_counts["ERROR"] and exec_counts["ERROR"] / max(1, len(records)) > 0.2:
        lines.append("> **环境异常告警**：ERROR 率 %.1f%% > 20%%，本轮结果不作为版本结论。"
                     % (exec_counts["ERROR"] / len(records) * 100))
        lines.append("")
    lines.append("> PASS=有实质回答；WARN=疑似未取到数据（需人工复核）；FAIL=Tool 命中但业务侧失败；ERROR=请求失败。")
    lines.append("")
    lines.append("## 三、一级维度得分")
    lines.append("")
    lines.append("| 一级维度 | 名称 | 得分 | 有效二级数 |")
    lines.append("|---|---|---|---|")
    for l1 in ("A", "B", "C", "D"):
        v = l1_scores[l1]
        lines.append("| %s | %s | %s | %d |"
                     % (l1, v["dimension_name"],
                        v["score"] if v["score"] is not None else "本轮未覆盖", v["valid_l2"]))
    lines.append("")
    lines.append("## 四、二级维度明细")
    lines.append("")
    lines.append("| 二级维度 | 题量 | 得分 | 说明 |")
    lines.append("|---|---|---|---|")
    for k, v in sorted(l2_scores.items()):
        lines.append("| %s%s | %d | %.2f | %s |"
                     % (k[0], k[1], v["count"], v["score"],
                        "" if v["enough"] else "样本不足（<3），不参与一级聚合"))
    lines.append("")
    lines.append("## 五、失分归因（未命中采分点 TOP10）")
    lines.append("")
    missed_points.sort(key=lambda x: -x["points"])
    if missed_points:
        lines.append("| 题号 | 维度 | 采分点 | 分值 | 未命中原因 |")
        lines.append("|---|---|---|---|---|")
        for m in missed_points[:10]:
            lines.append("| %s | %s | %s | %.0f | %s |"
                         % (m["case_id"], m["dimension"], m["point_id"], m["points"],
                            str(m["reason"]).replace("|", "\\|")))
    else:
        lines.append("无失分。")
    lines.append("")

    if args.baseline:
        base = index_by(read_jsonl(args.baseline), "case_id")
        regressions = []
        for cid, cur in per_case.items():
            old = base.get(cid)
            if not old:
                continue
            old_score, _, _ = effective_score(old, keys.get(cid))
            delta = cur["score"] - old_score
            if delta <= -10:
                regressions.append((cid, "%s/%s" % (cur["dimension_l1"], cur["dimension_l2"]),
                                    old_score, cur["score"], delta))
        regressions.sort(key=lambda x: x[4])
        lines.append("## 六、回归题清单（降幅 ≥10 分）")
        lines.append("")
        if regressions:
            lines.append("| 题号 | 维度 | 上轮 | 本轮 | 降幅 |")
            lines.append("|---|---|---|---|---|")
            for cid, dim, o, s, d in regressions:
                lines.append("| %s | %s | %.2f | %.2f | **%.2f** |" % (cid, dim, o, s, d))
        else:
            lines.append("无回归题。")
        lines.append("")
        lines.append("## 七、结论与改进建议")
    else:
        lines.append("## 六、结论与改进建议")
    lines.append("")
    weak = sorted([v for v in l1_scores.values() if v["score"] is not None], key=lambda x: x["score"])
    if weak:
        lines.append("- **短板维度**：%s（%.2f 分），建议优先补充该维度的标准答案与用例覆盖。"
                     % (weak[0]["dimension_name"], weak[0]["score"]))
        strong = sorted([v for v in l1_scores.values() if v["score"] is not None],
                        key=lambda x: -x["score"])[0]
        lines.append("- **优势维度**：%s（%.2f 分）。" % (strong["dimension_name"], strong["score"]))
    if exec_counts["WARN"]:
        lines.append("- **待复核**：%d 条 WARN（疑似未取到数据/无权限），需人工确认是平台权限还是知识缺失。"
                     % exec_counts["WARN"])
    if exec_counts["FAIL"]:
        lines.append("- **平台可用性**：%d 条 FAIL 属业务侧调用异常，非回答质量问题，建议换时段补跑。"
                     % exec_counts["FAIL"])
    lines.append("- 总分与等级均基于**等权临时口径**，权重确定后需回溯重算历史版本。")
    lines.append("")

    report_path = args.report or os.path.join(
        os.path.dirname(os.path.abspath(card_path)), "..", "05-报告与看板",
        "评测报告-%s.md" % card["judge_file"].replace("judge-", "").replace(".jsonl", ""))
    report_path = os.path.normpath(report_path)
    os.makedirs(os.path.dirname(os.path.abspath(report_path)), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))
    print("[完成] 评测报告：%s" % report_path)
    if total is None:
        print("[小结] 计入评分 %d 题；无任一二级维度达到 3 题门槛，按契约不出总分（样本不足不下结论）。"
              % len(per_case))
    else:
        print("[小结] 计入评分 %d 题，总分 %s（%s，等权临时口径）"
              % (len(per_case), total, card["grade"]))


def main():
    ap = argparse.ArgumentParser(description="评测判分辅助器")
    sub = ap.add_subparsers(dest="command", required=True)

    p1 = sub.add_parser("prepare-review", help="生成待判分包")
    p1.add_argument("--records", required=True)
    p1.add_argument("--cases", required=True)
    p1.add_argument("--answer-key", required=True)
    p1.add_argument("--out", help="输出 Markdown 路径")
    p1.add_argument("--filter-status", help="只输出指定状态，逗号分隔，如 PASS,WARN")
    p1.add_argument("--limit", type=int)
    p1.set_defaults(func=cmd_prepare_review)

    p2 = sub.add_parser("summarize", help="汇总评分卡与报告")
    p2.add_argument("--judge", required=True)
    p2.add_argument("--records", required=True)
    p2.add_argument("--answer-key", help="用于交叉校验 must_have 与分值")
    p2.add_argument("--baseline", help="上一轮判分明细，用于回归对比")
    p2.add_argument("--scorecard", help="评分卡输出路径")
    p2.add_argument("--report", help="评测报告输出路径")
    p2.set_defaults(func=cmd_summarize)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
