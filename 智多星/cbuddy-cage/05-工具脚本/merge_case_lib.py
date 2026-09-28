#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库增量合并（allinpay-question-bank 阶段①②～⑦ 之间的合并步骤）

用途：把「基线案例库 + 若干分片」合并为新版本案例库，并强校验「老条目零改动」。
本脚本按通用工具实现（不写死批次名），后续版本迭代可复用。

用法：
  py -3 merge_case_lib.py --base <基线案例库.json> --out <输出.json>
                          --version 2.1.0
                          [--knowledge-shard <分片.json> ...]
                          [--question-shard <分片.json> ...]
                          [--note-append <追加到 meta.note 的文本>]

约定：
  1. 基线案例库的 knowledge[] / questions[] 逐字段深拷贝写入输出，不改动任何一个字段
     （仅 meta.version 与 meta.note 按参数更新）。
  2. 分片文件信封须含 knowledge[] 或 questions[]；同一分片中 ID 不得重复。
  3. 合并后执行三类强校验（失败即以非零退出码中止，不产出半成品）：
     - ID 唯一；
     - 题号连续（Q-001 起无缺号）；
     - 基线条目与输出中的同 ID 条目逐字段一致，且 version_introduced 未被改写。

退出码：0 成功；1 校验失败或参数错误。
"""
import argparse
import copy
import io
import json
import os
import re
import sys
from collections import OrderedDict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


def load_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def dump_json(path, data):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def collect(shard_paths, key):
    """按顺序收集分片中的条目，并做分片内 ID 去重检查。"""
    items = []
    for p in shard_paths or []:
        if not os.path.isfile(p):
            raise SystemExit("[FATAL] 分片文件不存在：%s" % p)
        d = load_json(p)
        part = d.get(key) or []
        id_field = "knowledge_id" if key == "knowledge" else "question_id"
        seen = set()
        for it in part:
            iid = it.get(id_field)
            if not iid:
                raise SystemExit("[FATAL] %s 中存在缺少 %s 的条目" % (p, id_field))
            if iid in seen:
                raise SystemExit("[FATAL] %s 分片内 %s 重复：%s" % (p, id_field, iid))
            seen.add(iid)
        items.extend(part)
        print("  分片 %s：%s %d 条" % (os.path.basename(p), key, len(part)))
    return items


def main():
    ap = argparse.ArgumentParser(description="案例库增量合并（含老条目零改动校验）")
    ap.add_argument("--base", required=True, help="基线案例库 JSON")
    ap.add_argument("--out", required=True, help="输出案例库 JSON")
    ap.add_argument("--version", required=True, help="新版本号，如 2.1.0")
    ap.add_argument("--knowledge-shard", action="append", default=[], help="知识分片（可多次）")
    ap.add_argument("--question-shard", action="append", default=[], help="题目分片（可多次）")
    ap.add_argument("--note-append", default=None, help="追加到 meta.note 末尾的说明文本")
    args = ap.parse_args()

    if not os.path.isfile(args.base):
        raise SystemExit("[FATAL] 基线文件不存在：%s" % args.base)

    base = load_json(args.base)
    base_k = base.get("knowledge") or []
    base_q = base.get("questions") or []
    print("基线：%s（knowledge %d / questions %d，version=%s）" % (
        os.path.basename(args.base), len(base_k), len(base_q),
        (base.get("meta") or {}).get("version")))

    print("读取分片：")
    add_k = collect(args.knowledge_shard, "knowledge")
    add_q = collect(args.question_shard, "questions")

    # ---------------- 合并（基线深拷贝，保证老条目零改动） ----------------
    out = copy.deepcopy(base)
    out["meta"] = copy.deepcopy(base.get("meta") or {})
    old_version = out["meta"].get("version")
    out["meta"]["version"] = args.version
    if args.note_append:
        note = out["meta"].get("note") or ""
        sep = "" if note.endswith("。") or not note else " "
        out["meta"]["note"] = (note + sep + args.note_append).strip()
    out["knowledge"] = copy.deepcopy(base_k) + copy.deepcopy(add_k)
    out["questions"] = copy.deepcopy(base_q) + copy.deepcopy(add_q)

    errors = []

    # ---------------- 校验 1：ID 唯一 ----------------
    for key, field in (("knowledge", "knowledge_id"), ("questions", "question_id")):
        ids = [x.get(field) for x in out[key]]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            errors.append("%s 存在重复 ID：%s" % (key, "、".join(dup)))

    # ---------------- 校验 2：题号连续、知识号连续 ----------------
    def seq_check(items, field, prefix):
        nums = sorted(int(re.sub(r"^[A-Z]-", "", i[field])) for i in items)
        expect = list(range(1, len(nums) + 1))
        if nums != expect:
            missing = sorted(set(expect) - set(nums))
            extra = sorted(set(nums) - set(expect))
            errors.append("%s 编号不连续：缺 %s；越界 %s" % (
                prefix, missing or "无", extra or "无"))
            return None
        return "%s-001 ~ %s-%03d（共 %d）" % (prefix, prefix, len(nums), len(nums))

    k_range = seq_check(out["knowledge"], "knowledge_id", "K")
    q_range = seq_check(out["questions"], "question_id", "Q")

    # ---------------- 校验 3：老条目逐字段一致 ----------------
    def frozen_check(base_items, out_items, field, label):
        out_map = {x.get(field): x for x in out_items}
        bad = []
        for it in base_items:
            iid = it.get(field)
            if iid not in out_map:
                bad.append("%s 丢失" % iid)
            elif out_map[iid] != it:
                bad.append("%s 字段被改动" % iid)
        if bad:
            errors.append("%s 老条目未保持原值（%d 条）：%s" % (
                label, len(bad), "、".join(bad[:10]) + ("……" if len(bad) > 10 else "")))
        return len(base_items) - len(bad)

    kept_k = frozen_check(base_k, out["knowledge"], "knowledge_id", "知识")
    kept_q = frozen_check(base_q, out["questions"], "question_id", "题目")

    # 老题 version_introduced 不得被改写
    for it in out["questions"][:len(base_q)]:
        if it.get("version_introduced") != "2.0.0":
            errors.append("%s 的 version_introduced 被改写为 %r" % (
                it.get("question_id"), it.get("version_introduced")))
            break

    # 新增条目 version_introduced 必须为新版本
    for it in out["questions"][len(base_q):]:
        if it.get("version_introduced") != args.version:
            errors.append("%s 的 version_introduced=%r ≠ %s" % (
                it.get("question_id"), it.get("version_introduced"), args.version))
            break

    if errors:
        print("")
        print("[FAIL] 合并校验未通过：")
        for e in errors:
            print("  - " + e)
        sys.exit(1)

    dump_json(args.out, out)

    print("")
    print("[OK] 合并完成：%s" % os.path.abspath(args.out))
    print("  version：%s → %s" % (old_version, args.version))
    print("  知识：%d（老 %d + 新 %d）；题号 %s" % (len(out["knowledge"]), kept_k, len(add_k), k_range))
    print("  题目：%d（老 %d + 新 %d）；题号 %s" % (len(out["questions"]), kept_q, len(add_q), q_range))
    print("  老条目零改动校验：知识 %d/%d、题目 %d/%d 逐字段一致" % (
        kept_k, len(base_k), kept_q, len(base_q)))


if __name__ == "__main__":
    main()
