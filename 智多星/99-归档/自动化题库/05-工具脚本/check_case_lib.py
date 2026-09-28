#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库校验与分布统计（allinpay-question-bank 阶段⑥ 机审）

覆盖 SOP §6.1 的 M1–M10：

  M1  回链完整性     knowledge_id / answer_source 齐全，block_id 指向真实存在的块
  M2  摘录可核       source / answer_source 的 snippet 在源文档中（去空白后）命中
  M3  题面自包含     题面不得出现「根据资料 / 如上所述 / 上文指出」等依赖上下文措辞
  M4  相似查重       题面两两字符 3-gram 相似度 > 0.85 → 告警
  M5  口径一致性     同一知识点被多题引用时，答案中的数值/周期口径不得互相冲突（粗查）
  M6  覆盖检查       core 知识 100% 出题；advanced 难度占比落在 15–25%
  M7  行业外检查     题面/答案不得出现非支付领域实体（粗查）
  M8  难度校准       各难度题量与 SOP 目标构成的差异（需人工复核确认）
  M9  采分点合规     rubric 2–5 条、合计 = 100、至少 1 条 must_have、must_have_cap = 60
  M10 维度归属完备   每题 dimension_l1/l2 均在体系内且 l2.parent == l1

另有基础结构与标识检查（B 组）：
  B1 必填字段  B2 ID 规范与唯一性  B3 set_membership / difficulty / question_type 取值合法
  B4 knowledge_ids 引用存在       B5 摘要一致性（question.knowledge_ids 必含 knowledge_id）

用法：
  py -3 check_case_lib.py <案例库.json> [--stats] [--json] [--strict]
                          [--source-doc <原文.md>] [--blocks-index <INDEX.md>]

  --stats         额外输出分布统计
  --json          以 JSON 输出（便于流水线消费）
  --strict        告警亦视为失败
  --source-doc    用 M2 摘录可核的源文档；缺省自动探测同批次 00-资料/*.md
  --blocks-index  用 M1 合法块清单；缺省自动探测同批次 02-blocks/INDEX.md

退出码：0 通过；1 存在错误（或 --strict 下有告警）。
"""
import argparse
import io
import json
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# ---------------------------------------------------------------- 常量与契约

REQUIRED_KNOWLEDGE = ["knowledge_id", "title", "type", "level", "content", "boundary",
                      "dimension_l1", "dimension_l2", "keywords", "source"]
REQUIRED_QUESTION = ["question_id", "knowledge_id", "knowledge_ids", "dimension_l1", "dimension_l2",
                     "question_type", "difficulty", "question", "standard_answer", "rubric",
                     "scoring", "red_line", "set_membership", "version_introduced",
                     "question_weight", "answer_source", "review_status"]
REQUIRED_SOURCE = ["doc_id", "chapter", "block_id", "snippet"]

ID_PATTERNS = {
    "knowledge_id": re.compile(r"^K-\d{3,}$"),
    "question_id": re.compile(r"^Q-\d{3,}$"),
    "point_id": re.compile(r"^P\d+$"),
}

KNOWLEDGE_LEVELS = {"core", "regular", "edge"}
KNOWLEDGE_TYPES = {"concept", "role", "rule", "process", "pricing", "operation",
                   "exception", "interface", "risk"}
DIFFICULTIES = {"basic", "intermediate", "advanced"}
QUESTION_TYPES = {"short_answer", "scenario", "decision", "choice", "tool_use", "multi-step"}
SET_MEMBERSHIPS = {"frozen", "holdout", "dev"}

ADVANCED_RATIO_MIN, ADVANCED_RATIO_MAX = 0.15, 0.25
SIMILARITY_THRESHOLD = 0.85

DEPEND_PATTERNS = ["根据资料", "根据文档", "根据上述", "根据上文", "结合资料", "请结合资料",
                   "如上所述", "如上", "上述内容", "上述资料", "上文指出", "上文所述",
                   "本文档", "该文档", "前述资料", "见上文", "见上述", "前面提到",
                   "如题所述", "承上文"]

OUT_OF_DOMAIN_WORDS = ["保险理赔", "证券开户", "房地产", "影视投资", "餐饮外卖", "机票预订",
                       "酒店预订", "医药采购", "教育培训", "跨境电商"]

NUMERIC_PATTERN = re.compile(r"\d+(?:\.\d+)?\s*(?:%|个工作日|个自然日|个|天|级|元|笔|次|小时|分钟|秒)")


# ---------------------------------------------------------------- 工具函数

def load_json(path):
    with io.open(path, encoding="utf-8") as f:
        return json.load(f)


def norm_text(s):
    """去空白 + 全角标点归一，用于摘录命中与相似度计算。"""
    s = s or ""
    s = s.replace("\u3000", "")
    s = re.sub(r"\s+", "", s)
    return s


def shingles(s, n=3):
    t = norm_text(s)
    if len(t) <= n:
        return {t} if t else set()
    return {t[i:i + n] for i in range(len(t) - n + 1)}


def jaccard(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


class Report(object):
    """机审结果收集器。"""

    def __init__(self):
        self.errors = []
        self.warnings = []
        self.infos = []
        self.rule_stats = OrderedDict()

    def error(self, rule, msg):
        self.errors.append({"rule": rule, "msg": msg})

    def warn(self, rule, msg):
        self.warnings.append({"rule": rule, "msg": msg})

    def info(self, rule, msg):
        self.infos.append({"rule": rule, "msg": msg})

    def set_rule(self, rule, name, passed, detail=""):
        self.rule_stats[rule] = {"name": name, "passed": bool(passed), "detail": detail}


# ---------------------------------------------------------------- 自动探测

def detect_source_doc(case_lib_path):
    base = os.path.dirname(os.path.abspath(case_lib_path))
    d = os.path.join(base, "00-资料")
    if os.path.isdir(d):
        for fn in sorted(os.listdir(d)):
            if fn.lower().endswith((".md", ".txt")):
                return os.path.join(d, fn)
    return None


def detect_blocks_index(case_lib_path):
    base = os.path.dirname(os.path.abspath(case_lib_path))
    p = os.path.join(base, "02-blocks", "INDEX.md")
    return p if os.path.isfile(p) else None


def detect_blocks_dir(case_lib_path):
    base = os.path.dirname(os.path.abspath(case_lib_path))
    d = os.path.join(base, "02-blocks")
    return d if os.path.isdir(d) else None


def load_blocks_text(blocks_dir):
    """合并全部分块文件正文，用于 M2 的二级命中（规则陈述型摘录）。"""
    if not blocks_dir:
        return ""
    parts = []
    for fn in sorted(os.listdir(blocks_dir)):
        if fn.lower().endswith(".md"):
            with io.open(os.path.join(blocks_dir, fn), encoding="utf-8") as f:
                parts.append(f.read())
    return "\n".join(parts)


def parse_block_ids(index_path):
    if not index_path or not os.path.isfile(index_path):
        return set()
    with io.open(index_path, encoding="utf-8") as f:
        text = f.read()
    return set(re.findall(r"BLK-[A-Za-z0-9]+-\d{3,}", text))


# ---------------------------------------------------------------- 各规则实现

def check_base_and_ids(data, rp):
    """B1/B2：必填字段与 ID 规范。"""
    meta = data.get("meta")
    if not isinstance(meta, dict):
        rp.error("B1", "缺少 meta 对象")
        meta = {}
    for field in ("case_lib_id", "version", "domain", "evaluation_system", "source_docs"):
        if not meta.get(field):
            rp.error("B1", "meta 缺少必填字段：%s" % field)

    seen_k, seen_q = set(), set()
    for k in data.get("knowledge") or []:
        kid = k.get("knowledge_id")
        miss = [f for f in REQUIRED_KNOWLEDGE if k.get(f) in (None, "", [], {})]
        if miss:
            rp.error("B1", "%s 知识条目缺少字段：%s" % (kid or "<无ID>", ", ".join(miss)))
        if not kid:
            continue
        if not ID_PATTERNS["knowledge_id"].match(kid):
            rp.error("B2", "knowledge_id 不符合规范 ^K-\\d{3,}$：%s" % kid)
        if kid in seen_k:
            rp.error("B2", "knowledge_id 重复：%s" % kid)
        seen_k.add(kid)
        if k.get("level") and k["level"] not in KNOWLEDGE_LEVELS:
            rp.error("B3", "%s level 取值非法：%s" % (kid, k["level"]))
        if k.get("type") and k["type"] not in KNOWLEDGE_TYPES:
            rp.warn("B3", "%s type 不在标准类型表内：%s" % (kid, k["type"]))
        src = k.get("source") or {}
        for f in REQUIRED_SOURCE:
            if not src.get(f):
                rp.error("M1", "%s 的 source.%s 缺失" % (kid, f))

    for q in data.get("questions") or []:
        qid = q.get("question_id")
        miss = [f for f in REQUIRED_QUESTION if q.get(f) in (None, "", [], {})]
        if miss:
            rp.error("B1", "%s 题目缺少字段：%s" % (qid or "<无ID>", ", ".join(miss)))
        if not qid:
            continue
        if not ID_PATTERNS["question_id"].match(qid):
            rp.error("B2", "question_id 不符合规范 ^Q-\\d{3,}$：%s" % qid)
        if qid in seen_q:
            rp.error("B2", "question_id 重复：%s" % qid)
        seen_q.add(qid)
        if q.get("difficulty") and q["difficulty"] not in DIFFICULTIES:
            rp.error("B3", "%s difficulty 取值非法：%s" % (qid, q["difficulty"]))
        if q.get("question_type") and q["question_type"] not in QUESTION_TYPES:
            rp.warn("B3", "%s question_type 非常用取值：%s" % (qid, q["question_type"]))
        if q.get("set_membership") and q["set_membership"] not in SET_MEMBERSHIPS:
            rp.error("B3", "%s set_membership 取值非法：%s" % (qid, q["set_membership"]))
        ids = q.get("knowledge_ids") or []
        if q.get("knowledge_id") and q["knowledge_id"] not in ids:
            rp.error("B5", "%s 的 knowledge_ids 未包含主知识 knowledge_id=%s" % (qid, q["knowledge_id"]))
    return seen_k, seen_q


def check_m1(data, block_ids, rp):
    """M1 回链完整性：题目回链指向已存在的块与已存在的知识。"""
    known_blocks = block_ids or set()
    k_ids = {k.get("knowledge_id") for k in data.get("knowledge") or []}
    bad = 0
    for q in data.get("questions") or []:
        qid = q.get("question_id")
        for kid in q.get("knowledge_ids") or []:
            if kid not in k_ids:
                rp.error("M1", "%s 引用了不存在的知识点：%s" % (qid, kid))
                bad += 1
        src = q.get("answer_source") or {}
        for f in REQUIRED_SOURCE:
            if not src.get(f):
                rp.error("M1", "%s 的 answer_source.%s 缺失" % (qid, f))
                bad += 1
        bid = src.get("block_id")
        if bid and known_blocks and bid not in known_blocks:
            rp.error("M1", "%s 的 block_id 不在分块索引内：%s" % (qid, bid))
            bad += 1
    rp.set_rule("M1", "回链完整性", bad == 0,
                "块索引 %d 个；异常 %d 处" % (len(known_blocks), bad))


def check_m2(data, source_text, blocks_text, rp):
    """M2 摘录可核：snippet 去空白后须在源文档原文或分块规则陈述中命中。

    命中优先级：源文档原文 > 分块文件；两者皆未命中则告警，需人工复核。
    """
    if not source_text and not blocks_text:
        rp.set_rule("M2", "摘录可核", True, "未提供源文档/分块，跳过")
        return
    hay_src, hay_blk = norm_text(source_text), norm_text(blocks_text)
    items = [(k.get("knowledge_id"), (k.get("source") or {}).get("snippet"))
             for k in data.get("knowledge") or []]
    items += [(q.get("question_id"), (q.get("answer_source") or {}).get("snippet"))
              for q in data.get("questions") or []]
    from_src = from_blk = 0
    miss = []
    for iid, sn in items:
        if not sn:
            continue
        t = norm_text(sn)
        if hay_src and t in hay_src:
            from_src += 1
        elif hay_blk and t in hay_blk:
            from_blk += 1
        else:
            miss.append(iid)
    for m in miss:
        rp.warn("M2", "%s 的 snippet 未在源文档/分块文件中命中（去空白比对）" % m)
    rp.set_rule("M2", "摘录可核", not miss,
                "原文命中 %d、分块命中 %d、未命中 %d" % (from_src, from_blk, len(miss)))


def check_m3(data, rp):
    """M3 题面自包含：检出依赖上下文措辞。"""
    hit = []
    for q in data.get("questions") or []:
        txt = q.get("question") or ""
        for p in DEPEND_PATTERNS:
            if p in txt:
                hit.append("%s（命中「%s」）" % (q.get("question_id"), p))
                break
    for h in hit:
        rp.warn("M3", "题面存在依赖上下文措辞：%s" % h)
    rp.set_rule("M3", "题面自包含", not hit, "告警 %d 题" % len(hit))


def check_m4(data, rp):
    """M4 相似查重：题面两两 3-gram 相似度 > 0.85。"""
    qs = data.get("questions") or []
    grams = [(q.get("question_id"), shingles(q.get("question"))) for q in qs]
    hits = []
    for i in range(len(grams)):
        for j in range(i + 1, len(grams)):
            sim = jaccard(grams[i][1], grams[j][1])
            if sim > SIMILARITY_THRESHOLD:
                hits.append((grams[i][0], grams[j][0], sim))
    for a, b, sim in hits:
        rp.warn("M4", "题面高度相似（%.2f）：%s ↔ %s" % (sim, a, b))
    rp.set_rule("M4", "相似查重", not hits, "超阈值 %d 对" % len(hits))


def check_m5(data, rp):
    """M5 口径一致性（粗查）：同一知识点被多题引用时，答案数值口径不得冲突。"""
    by_k = defaultdict(list)
    for q in data.get("questions") or []:
        for kid in q.get("knowledge_ids") or []:
            by_k[kid].append(q)
    conflicts = []
    for kid, qs in by_k.items():
        if len(qs) < 2:
            continue
        seen = defaultdict(set)
        for q in qs:
            for num in NUMERIC_PATTERN.findall("%s %s" % (q.get("question") or "",
                                                          q.get("standard_answer") or "")):
                token = norm_text(num)
                seen[token].add(q.get("question_id"))
        # 同一知识点下若出现同一量纲的多个不同值，提示人工核对（不判错）
        buckets = defaultdict(set)
        for token, qids in seen.items():
            unit = re.sub(r"[\d.]+", "", token)
            buckets[unit].add(token)
        for unit, values in buckets.items():
            if unit and len(values) > 1:
                conflicts.append("%s 出现 %d 个不同「%s」口径：%s" % (
                    kid, len(values), unit, "、".join(sorted(values))))
    for c in conflicts:
        rp.info("M5", "口径粗查提示：" + c)
    rp.set_rule("M5", "口径一致性", True,
                "粗查提示 %d 条（需人工/LLM 复核）" % len(conflicts))


def check_m6(data, rp):
    """M6 覆盖检查：core 100% 出题；advanced 占比 15–25%。"""
    core = [k.get("knowledge_id") for k in data.get("knowledge") or [] if k.get("level") == "core"]
    covered = set()
    for q in data.get("questions") or []:
        covered.update(q.get("knowledge_ids") or [])
    uncovered = [c for c in core if c not in covered]
    for c in uncovered:
        rp.error("M6", "core 知识未被任何题目覆盖：%s" % c)

    qs = data.get("questions") or []
    adv = sum(1 for q in qs if q.get("difficulty") == "advanced")
    ratio = adv / float(len(qs)) if qs else 0.0
    if qs and not (ADVANCED_RATIO_MIN <= ratio <= ADVANCED_RATIO_MAX):
        rp.warn("M6", "advanced 占比 %.1f%% 不在 %d–%d%% 区间" % (
            ratio * 100, ADVANCED_RATIO_MIN * 100, ADVANCED_RATIO_MAX * 100))
    rp.set_rule("M6", "覆盖检查", not uncovered,
                "core %d/%d 覆盖；advanced %d/%d = %.1f%%" % (
                    len(core) - len(uncovered), len(core), adv, len(qs), ratio * 100))
    return ratio


def check_m7(data, rp):
    """M7 行业外检查（粗查）：题面/答案不得出现明显非支付领域实体。"""
    hits = []
    for q in data.get("questions") or []:
        blob = "%s %s %s" % (q.get("question") or "", q.get("standard_answer") or "",
                             q.get("context") or "")
        for w in OUT_OF_DOMAIN_WORDS:
            if w in blob:
                hits.append("%s（%s）" % (q.get("question_id"), w))
    for h in hits:
        rp.info("M7", "行业外实体粗查提示：" + h)
    rp.set_rule("M7", "行业外检查", True, "粗查提示 %d 条（需人工/LLM 复核）" % len(hits))


def check_m8(data, rp):
    """M8 难度校准：统计各难度构成，与 SOP 目标（40/40/20）对比。"""
    qs = data.get("questions") or []
    n = len(qs) or 1
    dc = Counter(q.get("difficulty") for q in qs)
    detail = "basic %.1f%% / intermediate %.1f%% / advanced %.1f%%（SOP 目标 40/40/20）" % (
        dc.get("basic", 0) * 100.0 / n, dc.get("intermediate", 0) * 100.0 / n,
        dc.get("advanced", 0) * 100.0 / n)
    rp.set_rule("M8", "难度校准", True, detail + "（需人工抽样确认标注准确性）")


def check_m9(data, rp):
    """M9 采分点合规：2–5 条、合计 100、至少 1 条 must_have、must_have_cap=60。"""
    bad = 0
    for q in data.get("questions") or []:
        qid = q.get("question_id")
        rub = q.get("rubric") or []
        if not (2 <= len(rub) <= 5):
            rp.error("M9", "%s 采分点条数 %d 不在 2–5 之间" % (qid, len(rub)))
            bad += 1
        total = 0
        for p in rub:
            pid = p.get("point_id")
            if not pid or not ID_PATTERNS["point_id"].match(str(pid)):
                rp.error("M9", "%s 采分点编号不符合 ^P\\d+$：%s" % (qid, pid))
                bad += 1
            if not p.get("point"):
                rp.error("M9", "%s 的 %s 缺少 point 文本" % (qid, pid))
                bad += 1
            try:
                total += int(p.get("points", 0))
            except (TypeError, ValueError):
                rp.error("M9", "%s 的 %s points 非整数：%r" % (qid, pid, p.get("points")))
                bad += 1
        if total != 100:
            rp.error("M9", "%s 采分点合计 %d ≠ 100" % (qid, total))
            bad += 1
        if not any(p.get("must_have") for p in rub):
            rp.error("M9", "%s 缺少 must_have=true 的必答采分点" % qid)
            bad += 1
        cap = (q.get("scoring") or {}).get("must_have_cap")
        if cap != 60:
            rp.error("M9", "%s must_have_cap=%r ≠ 60" % (qid, cap))
            bad += 1
        if (q.get("scoring") or {}).get("scale") != "points_100":
            rp.warn("M9", "%s scoring.scale 非 points_100：%r" % (qid, (q.get("scoring") or {}).get("scale")))
    rp.set_rule("M9", "采分点合规", bad == 0, "异常 %d 处" % bad)


def check_m10(data, rp):
    """M10 维度归属完备：l1/l2 在体系内且 l2.parent == l1。"""
    es = (data.get("meta") or {}).get("evaluation_system") or {}
    dims = es.get("dimensions") or []
    l1 = {d.get("code") for d in dims if d.get("level") == "l1"}
    l2 = {d.get("code"): d.get("parent") for d in dims if d.get("level") == "l2"}
    bad = 0
    targets = list(data.get("knowledge") or []) + list(data.get("questions") or [])
    for item in targets:
        iid = item.get("knowledge_id") or item.get("question_id")
        a, b = item.get("dimension_l1"), item.get("dimension_l2")
        if a not in l1:
            rp.error("M10", "%s 的 dimension_l1 不在体系内：%s" % (iid, a))
            bad += 1
        if b not in l2:
            rp.error("M10", "%s 的 dimension_l2 不在体系内：%s" % (iid, b))
            bad += 1
        elif a and l2.get(b) != a:
            rp.error("M10", "%s 的 dimension_l2=%s 的 parent=%s ≠ dimension_l1=%s" % (
                iid, b, l2.get(b), a))
            bad += 1
    # 维度均衡：每个二级维度 ≥3 题（评价体系 §3）
    cnt = Counter(q.get("dimension_l2") for q in data.get("questions") or [])
    thin = ["%s=%d" % (c, cnt.get(c, 0)) for c in sorted(l2) if cnt.get(c, 0) < 3]
    if thin:
        rp.warn("M10", "二级维度题量不足 3 题：%s" % "、".join(thin))
    rp.set_rule("M10", "维度归属完备", bad == 0, "异常 %d 处；题量不足维度 %d 个" % (bad, len(thin)))


# ---------------------------------------------------------------- 统计

def build_stats(data):
    ks, qs = data.get("knowledge") or [], data.get("questions") or []
    meta = data.get("meta") or {}
    es = meta.get("evaluation_system") or {}
    dims = {x.get("code"): x.get("name") for x in es.get("dimensions") or []}
    n = len(qs) or 1

    used = defaultdict(list)
    for q in qs:
        for kid in q.get("knowledge_ids") or []:
            used[kid].append(q.get("question_id"))

    levels = Counter(k.get("level") for k in ks)
    stats = OrderedDict()
    stats["case_lib_id"] = meta.get("case_lib_id")
    stats["version"] = meta.get("version")
    stats["knowledge_total"] = len(ks)
    stats["knowledge_by_level"] = {k: levels.get(k, 0) for k in ("core", "regular", "edge")}
    stats["question_total"] = len(qs)
    stats["difficulty"] = OrderedDict(
        (k, {"count": Counter(q.get("difficulty") for q in qs).get(k, 0),
             "ratio": "%.1f%%" % (Counter(q.get("difficulty") for q in qs).get(k, 0) * 100.0 / n)})
        for k in ("basic", "intermediate", "advanced"))
    stats["question_type"] = dict(Counter(q.get("question_type") for q in qs).most_common())
    stats["dimension_l1"] = dict(Counter(q.get("dimension_l1") for q in qs).most_common())
    stats["dimension_l2"] = OrderedDict(
        ("%s(%s)" % (k, dims.get(k, "")), v) for k, v in Counter(
            q.get("dimension_l2") for q in qs).most_common())
    stats["set_membership"] = dict(Counter(q.get("set_membership") for q in qs))
    stats["version_introduced"] = dict(Counter(q.get("version_introduced") for q in qs))
    multi = sum(1 for q in qs if len(q.get("knowledge_ids") or []) > 1)
    stats["multi_knowledge_questions"] = multi
    stats["question_per_knowledge"] = "%.2f" % (len(qs) / float(len(ks)) if ks else 0)
    uncovered = [k.get("knowledge_id") for k in ks if k.get("knowledge_id") not in used]
    stats["knowledge_without_question"] = uncovered
    return stats


# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="案例库校验与分布统计（机审 M1–M10）")
    ap.add_argument("file", help="案例库 JSON 路径")
    ap.add_argument("--stats", action="store_true", help="输出分布统计")
    ap.add_argument("--json", action="store_true", help="以 JSON 输出（流水线消费）")
    ap.add_argument("--strict", action="store_true", help="告警亦视为失败")
    ap.add_argument("--source-doc", default=None, help="M2 摘录可核用源文档（.md/.txt）")
    ap.add_argument("--blocks-index", default=None, help="M1 块索引 INDEX.md 路径")
    ap.add_argument("--blocks-dir", default=None, help="M2 二级命中用分块目录（含 blocks-*.md）")
    args = ap.parse_args()

    if not os.path.isfile(args.file):
        print("[FATAL] 文件不存在：%s" % args.file)
        sys.exit(1)

    data = load_json(args.file)
    rp = Report()

    src_path = args.source_doc or detect_source_doc(args.file)
    source_text = ""
    if src_path and os.path.isfile(src_path):
        with io.open(src_path, encoding="utf-8") as f:
            source_text = f.read()

    idx_path = args.blocks_index or detect_blocks_index(args.file)
    block_ids = parse_block_ids(idx_path)
    blocks_dir = args.blocks_dir or detect_blocks_dir(args.file)
    blocks_text = load_blocks_text(blocks_dir)

    check_base_and_ids(data, rp)
    check_m1(data, block_ids, rp)
    check_m2(data, source_text, blocks_text, rp)
    check_m3(data, rp)
    check_m4(data, rp)
    check_m5(data, rp)
    check_m6(data, rp)
    check_m7(data, rp)
    check_m8(data, rp)
    check_m9(data, rp)
    check_m10(data, rp)

    stats = build_stats(data) if (args.stats or args.json) else None
    ok = not rp.errors and not (args.strict and rp.warnings)

    if args.json:
        out = OrderedDict()
        out["file"] = os.path.abspath(args.file)
        out["ok"] = ok
        out["errors"] = rp.errors
        out["warnings"] = rp.warnings
        out["infos"] = rp.infos
        out["rules"] = rp.rule_stats
        if stats:
            out["stats"] = stats
        print(json.dumps(out, ensure_ascii=False, indent=2))
        sys.exit(0 if ok else 1)

    print("文件：%s" % os.path.abspath(args.file))
    if source_text:
        print("源文档：%s" % os.path.abspath(src_path))
    if block_ids:
        print("块索引：%s（%d 块）" % (os.path.abspath(idx_path), len(block_ids)))
    if blocks_dir:
        print("分块目录：%s" % os.path.abspath(blocks_dir))
    print("")

    for rule, st in rp.rule_stats.items():
        print("%-4s %-14s %s  %s" % (rule, st["name"], "[PASS]" if st["passed"] else "[FAIL]",
                                     st["detail"]))
    print("")

    if rp.errors:
        print("错误（%d）:" % len(rp.errors))
        for e in rp.errors:
            print("  [%s] %s" % (e["rule"], e["msg"]))
        print("")
    if rp.warnings:
        print("告警（%d）:" % len(rp.warnings))
        for w in rp.warnings:
            print("  [%s] %s" % (w["rule"], w["msg"]))
        print("")
    if rp.infos:
        print("提示（%d，需人工/LLM 复核）:" % len(rp.infos))
        for i in rp.infos:
            print("  [%s] %s" % (i["rule"], i["msg"]))
        print("")

    if stats:
        print("分布统计：")
        print("  知识：%d（core %d / regular %d / edge %d）" % (
            stats["knowledge_total"], stats["knowledge_by_level"]["core"],
            stats["knowledge_by_level"]["regular"], stats["knowledge_by_level"]["edge"]))
        print("  题目：%d（题/知识 %.2f，多知识点题 %d）" % (
            stats["question_total"], float(stats["question_per_knowledge"]),
            stats["multi_knowledge_questions"]))
        print("  难度：" + "、".join("%s %d(%s)" % (k, v["count"], v["ratio"])
                                     for k, v in stats["difficulty"].items()))
        print("  题型：" + "、".join("%s %d" % (k, v) for k, v in stats["question_type"].items()))
        print("  一级维度：" + "、".join("%s %d" % (k, v) for k, v in stats["dimension_l1"].items()))
        print("  二级维度：" + "、".join("%s %d" % (k, v) for k, v in stats["dimension_l2"].items()))
        print("  集合：" + "、".join("%s %d" % (k, v) for k, v in stats["set_membership"].items()))
        print("  引入版本：" + "、".join("%s %d" % (k, v) for k, v in stats["version_introduced"].items()))
        if stats["knowledge_without_question"]:
            print("  无题知识：" + "、".join(stats["knowledge_without_question"]))
        else:
            print("  无题知识：无")
        print("")

    n_err, n_warn = len(rp.errors), len(rp.warnings)
    if ok:
        print("[OK] 机审通过：错误 0，告警 %d（--strict 下告警视为失败）" % n_warn)
    else:
        print("[FAIL] 机审未通过：错误 %d，告警 %d" % (n_err, n_warn))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
