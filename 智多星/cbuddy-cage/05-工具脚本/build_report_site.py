#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
可视化报告站点生成器（数据驱动，永不手改 HTML）

  index.html    工作流介绍页：由 06-自动化测试/README.md + 材料清单 实时渲染
  reports.html  轮次报告页：由 03-执行产物 / 04-判分结果 / 05-报告与看板 聚合

同步机制：两页内容全部来自磁盘上的真实文件。
  - 改了工作流（README / 契约 / 目录）→ 重跑本脚本，index 自动同步
  - 跑完一轮评测（产出 manifest / records / 评分卡 / 评测报告）→ 重跑本脚本，reports 自动多出一轮
  - 页脚显示 README 的 sha256 指纹，可核对线上页面与本地文档是否同源

用法：
  py -3 05-工具脚本/build_report_site.py
  py -3 05-工具脚本/build_report_site.py --demo   # 附一条"样例（非真实执行）"轮次，用于预览版面
  py -3 05-工具脚本/build_report_site.py --root "E:\cbuddy-cage\06-自动化测试" --out-dir "..."
"""

import argparse
import datetime
import glob
import hashlib
import html
import json
import os
import re
import sys
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

SCRIPT_NAME = "05-工具脚本/build_report_site.py"
STEP_NUMBERS = "①②③④⑤⑥⑦⑧"


# ---------------------------------------------------------------- 基础工具

def read_text(path):
    with open(path, "r", encoding="utf-8-sig") as fp:
        return fp.read()


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fp:
        for line in fp:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as fp:
        return json.load(fp)


def sha256_of(path):
    if not os.path.isfile(path):
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round((len(ordered) - 1) * pct))))
    return round(ordered[idx], 2)


# ---------------------------------------------------------------- Markdown 渲染

def esc(text):
    return html.escape(str(text), quote=False)


def inline(text):
    out = esc(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"\[([^\]]+)\]\((http[^)]+)\)", r'<a href="\2" target="_blank">\1</a>', out)
    return out


INLINE_STOP = re.compile(r"^(\||>|#{1,6}\s|\s*[-*]\s|\s*\d+\.\s|```)")


def render_table(rows):
    if len(rows) < 2:
        return "<p>%s</p>" % inline(" ".join(rows[0]))
    head = rows[0]
    body = [r for r in rows[2:] if not all(set(c) <= set("-: ") for c in r)]
    th = "".join("<th>%s</th>" % inline(c) for c in head)
    trs = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r) for r in body)
    return '<div class="table-wrap"><table><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (th, trs)


def md_to_html(text):
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            lang = s[3:].strip()
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            code = "\n".join(buf).strip("\n")
            if lang.lower() in ("powershell", "bash", "shell", "ps") and re.search(r"#\s*[①-⑧]", code):
                out.append(render_pipeline(code))
            else:
                out.append('<pre class="code"><code>%s</code></pre>' % esc(code))
            continue
        if set(s) == {"-"} or re.match(r"^-{3,}$", s):
            out.append('<hr class="rule"/>')
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            lv = len(m.group(1)) + 1  # 页面标题占 h1，正文整体下沉一级
            out.append("<h%d>%s</h%d>" % (lv, inline(m.group(2)), lv))
            i += 1
            continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            out.append('<blockquote>%s</blockquote>' % "<br/>".join(inline(x) for x in buf if x))
            continue
        if s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            out.append(render_table(rows))
            continue
        if re.match(r"^\d+\.\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip())
                i += 1
            out.append("<ol>%s</ol>" % "".join("<li>%s</li>" % inline(x) for x in items))
            continue
        if re.match(r"^[-*]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s+", "", lines[i]).strip())
                i += 1
            out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(x) for x in items))
            continue
        if re.match(r"^- \[[ xX]\]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*- \[[ xX]\]\s+", lines[i]):
                line = lines[i].strip()
                checked = line[3].lower() == "x"
                items.append((checked, re.sub(r"^\s*- \[[ xX]\]\s+", "", line)))
                i += 1
            rows = "".join(
                '<li class="check %s"><span class="box">%s</span>%s</li>'
                % ("done" if c else "todo", "✓" if c else "", inline(t))
                for c, t in items)
            out.append('<ul class="checklist">%s</ul>' % rows)
            continue
        buf = []
        while i < len(lines) and lines[i].strip() and not INLINE_STOP.match(lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        if buf:
            out.append("<p>%s</p>" % "<br/>".join(inline(x) for x in buf))
        else:
            i += 1
    return "\n".join(out)


STEP_RE = re.compile(r"^#\s*([①-⑧])\s+(.+)$")


def render_pipeline(code):
    """把八步命令块渲染成流水线卡片；步骤与命令均来自 README，改文档即同步。"""
    steps, cur = [], None
    for line in code.splitlines():
        m = STEP_RE.match(line.strip())
        if m:
            if cur:
                steps.append(cur)
            rest = m.group(2).strip()
            if "：" in rest:
                title, desc = rest.split("：", 1)
            elif ":" in rest:
                title, desc = rest.split(":", 1)
            else:
                title, desc = rest, ""
            cur = {"num": m.group(1), "title": title.strip(), "desc": desc.strip(), "cmd": []}
        else:
            if cur is None:
                cur = {"num": "", "title": "准备", "desc": "", "cmd": []}
            if line.strip():
                cur["cmd"].append(line.rstrip())
    if cur:
        steps.append(cur)
    cards = []
    for st in steps:
        cmd = ""
        if st["cmd"]:
            cmd = '<pre class="code cmd"><code>%s</code></pre>' % esc("\n".join(st["cmd"]))
        desc = '<p class="step-desc">%s</p>' % inline(st["desc"]) if st["desc"] else ""
        cards.append(
            '<li class="step"><span class="step-num">%s</span>'
            '<div class="step-body"><h4>%s</h4>%s%s</div></li>' % (st["num"], inline(st["title"]), desc, cmd))
    return '<ol class="pipeline">%s</ol>' % "".join(cards)


def split_sections(md_text):
    """按 H2 切分 README，返回 [(标题, html)]，首个块为标题之前的前言。"""
    parts = re.split(r"\n(?=## )", md_text)
    sections = []
    for idx, part in enumerate(parts):
        part = part.strip()
        if not part:
            continue
        lines = part.splitlines()
        if lines[0].startswith("## "):
            title = lines[0][3:].strip()
            body = "\n".join(lines[1:]).strip()
        elif lines[0].startswith("# "):
            title = "总览" if idx == 0 else lines[0][2:].strip()
            body = "\n".join(lines[1:]).strip()
        else:
            title, body = "说明", part
        sections.append((title, md_to_html(body)))
    return sections


# ---------------------------------------------------------------- 数据采集

def collect_cases(root):
    out = []
    for path in sorted(glob.glob(os.path.join(root, "02-测试用例", "*.jsonl"))):
        name = os.path.basename(path)
        if name.endswith(".answer_key.jsonl"):
            continue
        try:
            rows = read_jsonl(path)
        except Exception:
            continue
        dims = Counter("".join([r.get("dimension_l1", ""), r.get("dimension_l2", "")]) for r in rows)
        key_file = os.path.splitext(path)[0] + ".answer_key.jsonl"
        out.append({
            "name": name, "count": len(rows),
            "sha256": sha256_of(path)[:12],
            "has_key": os.path.isfile(key_file),
            "dimensions": dict(sorted(dims.items())),
        })
    return out


def collect_checklist(root):
    path = os.path.join(root, "01-接口与权限", "00-材料清单与接入登记.md")
    if not os.path.isfile(path):
        return None, 0, 0
    text = read_text(path)
    boxes = re.findall(r"^- \[([ xX])\]\s+(.*)$", text, re.M)
    done = sum(1 for c, _ in boxes if c.lower() == "x")
    return md_to_html(text), done, len(boxes)


def collect_execution(records):
    counts = Counter(r.get("status") for r in records)
    elapsed = [float(r.get("elapsed", 0)) for r in records]
    total = len(records)
    return {
        "total": total,
        "counts": {k: counts.get(k, 0) for k in ("PASS", "WARN", "FAIL", "ERROR")},
        "avg_elapsed": round(sum(elapsed) / len(elapsed), 2) if elapsed else 0.0,
        "p95_elapsed": percentile(elapsed, 0.95),
        "error_rate": round(counts.get("ERROR", 0) / total, 4) if total else 0.0,
        "fail_rate": round(counts.get("FAIL", 0) / total, 4) if total else 0.0,
    }


def collect_runs(root):
    runs = {}

    def ensure(rid):
        if rid not in runs:
            runs[rid] = {"id": rid, "manifest": None, "records": None,
                         "execution": None, "scorecard": None, "report_md": None, "sample": False}
        return runs[rid]

    for d in sorted(glob.glob(os.path.join(root, "03-执行产物", "run-*"))):
        rid = os.path.basename(d)
        run = ensure(rid)
        mpath = os.path.join(d, "manifest.json")
        if os.path.isfile(mpath):
            try:
                run["manifest"] = read_json(mpath)
            except Exception:
                pass
        rpath = os.path.join(d, "records.jsonl")
        if os.path.isfile(rpath):
            try:
                recs = read_jsonl(rpath)
                run["records"] = recs
                run["execution"] = collect_execution(recs)
            except Exception:
                pass

    for f in sorted(glob.glob(os.path.join(root, "04-判分结果", "评分卡-*.json"))):
        try:
            card = read_json(f)
        except Exception:
            continue
        rid = card.get("run_id") or os.path.basename(f)[len("评分卡-"):-len(".json")]
        ensure(rid)["scorecard"] = card

    for f in sorted(glob.glob(os.path.join(root, "05-报告与看板", "评测报告-*.md"))):
        base = os.path.basename(f)
        matched = None
        for rid in list(runs.keys()) + [None]:
            if rid and rid in base:
                matched = rid
                break
        if matched:
            runs[matched]["report_md"] = read_text(f)
        else:
            print("[提示] 评测报告未匹配到执行轮次，已忽略：%s" % base)

    ordered = sorted(runs.values(), key=lambda r: r["id"], reverse=True)
    for r in ordered:
        r.pop("records", None)  # 明细不进页面，仅保留统计
    return ordered


def demo_run():
    now = datetime.datetime.now()
    card = {
        "run_id": "sample-preview",
        "aggregation": "等权（一级维度均值），权重待定",
        "total_score": 76.4, "grade": "合格",
        "dimension_l1": {
            "A": {"score": 88.0, "dimension_name": "公司基础认知", "valid_l2": 1, "covered": True},
            "B": {"score": 72.5, "dimension_name": "业务系统认知", "valid_l2": 3, "covered": True},
            "C": {"score": 81.0, "dimension_name": "合规安全认知", "valid_l2": 2, "covered": True},
            "D": {"score": 64.0, "dimension_name": "服务与交互专业度", "valid_l2": 1, "covered": True},
        },
        "dimension_l2": {
            "BB1": {"score": 70.2, "count": 18, "enough": True},
            "BB3": {"score": 68.0, "count": 6, "enough": True},
            "BB4": {"score": 80.4, "count": 9, "enough": True},
            "CC2": {"score": 83.1, "count": 5, "enough": True},
            "CC3": {"score": 79.0, "count": 7, "enough": True},
            "DD1": {"score": 64.0, "count": 4, "enough": True},
        },
        "execution": {"counts": {"PASS": 41, "WARN": 4, "FAIL": 3, "ERROR": 0},
                      "executed": 48, "judged": 48, "scored": 46,
                      "avg_elapsed": 19.4, "p95_elapsed": 44.2},
        "score_distribution": {"<60": 3, "60-69": 7, "70-79": 12, "80-89": 18, "≥90": 6},
        "missed_top": [
            {"case_id": "Q-014", "dimension": "B/B1", "point_id": "P2", "points": 30,
             "reason": "未答出商户审批的多级流转顺序"},
            {"case_id": "Q-037", "dimension": "B/B3", "point_id": "P1", "points": 30,
             "reason": "未说明结算失败的重试与人工介入口径"},
            {"case_id": "Q-021", "dimension": "D/D1", "point_id": "P3", "points": 20,
             "reason": "未给出分步骤操作指引"},
        ],
    }
    return {
        "id": "sample-preview", "sample": True,
        "manifest": {"env": "test", "agent_tag": "ZDX-v样例", "driver": "zdx_api",
                     "caseset": "caseset-sft运营平台-v2.1.jsonl",
                     "caseset_sha256": "样例数据占位"[:12],
                     "params": {"model": "auto", "resGroupIds": "*", "timeout": 120}},
        "execution": {"total": 48, "counts": {"PASS": 41, "WARN": 4, "FAIL": 3, "ERROR": 0},
                      "avg_elapsed": 19.4, "p95_elapsed": 44.2, "error_rate": 0.0, "fail_rate": 0.0625},
        "scorecard": card, "report_md": None,
        "finished_at": now.strftime("%Y-%m-%d %H:%M"),
    }


# ---------------------------------------------------------------- 页面片段

def kpi(value, label, sub="", tone=""):
    return ('<div class="kpi %s"><div class="k">%s</div><div class="v">%s</div>'
            '<div class="d">%s</div></div>' % (tone, esc(label), esc(value), sub))


def bar_chart(items, unit="", max_value=None):
    """items: [(label, value, sub)]"""
    top = max_value or max([v for _, v, _ in items] or [1]) or 1
    rows = []
    for label, value, sub in items:
        if value is None:
            rows.append('<div class="bar"><span class="bar-l">%s</span>'
                        '<span class="bar-t"><i class="bar-f none" style="width:0"></i></span>'
                        '<span class="bar-v">本轮未覆盖</span></div>' % esc(label))
            continue
        pct = max(2, min(100, value / top * 100))
        tone = "ok" if value >= 80 else ("warn" if value >= 70 else "bad")
        rows.append('<div class="bar"><span class="bar-l">%s</span>'
                    '<span class="bar-t"><i class="bar-f %s" style="width:%.1f%%"></i></span>'
                    '<span class="bar-v">%.2f%s</span></div>'
                    % (esc(label), tone, pct, value, esc(unit)))
    return '<div class="bars">%s</div>' % "".join(rows)


def status_bar(counts, total):
    if not total:
        return ""
    segs = []
    for key, cls in (("PASS", "pass"), ("WARN", "warn"), ("FAIL", "fail"), ("ERROR", "err")):
        n = counts.get(key, 0)
        if not n:
            continue
        segs.append('<i class="seg %s" style="width:%.2f%%" title="%s %d"></i>' % (cls, n / total * 100, key, n))
    legend = "".join('<span class="lg %s">%s %d</span>' % (cls, key, counts.get(key, 0))
                     for key, cls in (("PASS", "pass"), ("WARN", "warn"), ("FAIL", "fail"), ("ERROR", "err")))
    return ('<div class="hbar">%s</div><div class="legend">%s</div>' % ("".join(segs), legend))


def render_run_panel(run):
    card = run.get("scorecard") or {}
    exec_part = run.get("execution") or card.get("execution") or {}
    counts = exec_part.get("counts", {})
    total_records = exec_part.get("total") or sum(counts.values())
    man = run.get("manifest") or {}

    parts = []
    # 基本信息
    meta_rows = [
        ("被测版本", man.get("agent_tag") or "—"),
        ("环境", man.get("env") or "—"),
        ("用例集", man.get("caseset") or "—"),
        ("用例集指纹", man.get("caseset_sha256") or "—"),
        (" driver", man.get("driver") or "—"),
    ]
    params = man.get("params") or {}
    meta_rows.append(("执行参数", "model=%s · resGroupIds=%s · timeout=%s"
                      % (params.get("model", "—"), params.get("resGroupIds", "—"), params.get("timeout", "—"))))
    parts.append(render_table([["项", "值"]] + [[k, v] for k, v in meta_rows]))

    # 执行健康度
    parts.append('<h3 class="sec">执行健康度</h3>')
    parts.append(status_bar(counts, total_records))
    health = ('<div class="kpis sm">%s%s%s%s</div>'
              % (kpi(counts.get("PASS", 0), "PASS", "有实质回答", "pass"),
                 kpi(counts.get("WARN", 0), "WARN", "疑似未取到数据", "warn"),
                 kpi(counts.get("FAIL", 0), "FAIL", "业务侧失败", "fail"),
                 kpi(counts.get("ERROR", 0), "ERROR", "请求失败", "err")))
    parts.append(health)
    parts.append('<p class="note">平均耗时 %.2fs ｜ P95 %.2fs ｜ 用例 %d 条</p>'
                 % (exec_part.get("avg_elapsed", 0), exec_part.get("p95_elapsed", 0), total_records))
    if exec_part.get("error_rate", 0) > 0.2:
        parts.append('<p class="alert bad">ERROR 率 %.1f%% &gt; 20%%：判为平台环境异常，本轮结果不作为版本结论。</p>'
                     % (exec_part["error_rate"] * 100))
    if exec_part.get("fail_rate", 0) > 0.3:
        parts.append('<p class="alert warn">FAIL 率 %.1f%% &gt; 30%%：业务侧大面积不可用，建议换时段补跑。</p>'
                     % (exec_part["fail_rate"] * 100))

    if not card:
        parts.append('<p class="note">本轮尚未生成评分卡。判分回填后运行 <code>e2e_score.py summarize</code> '
                     '即可在本页自动出分。</p>')
        return "".join(parts)

    # 总分与维度
    total_score = card.get("total_score")
    parts.append('<h3 class="sec">评分结果</h3>')
    parts.append('<div class="kpis sm">%s%s%s</div>'
                 % (kpi(total_score if total_score is not None else "—",
                        "总分（等权）", card.get("aggregation", ""), "hero"),
                    kpi(card.get("grade") or "—", "等级", "等权临时口径，权重待定", ""),
                    kpi(exec_part.get("scored", "—"), "计入评分", "仅 PASS / WARN", "")))
    if total_score is None:
        parts.append('<p class="alert warn">本轮无任一二级维度达到 3 题门槛，按契约不出总分（样本不足不下结论）。</p>')

    l1 = card.get("dimension_l1") or {}
    parts.append('<h4 class="sub">一级维度</h4>')
    parts.append(bar_chart([("%s %s" % (k, (l1[k].get("dimension_name") or "")),
                             l1[k].get("score"), "") for k in ("A", "B", "C", "D") if k in l1]))

    l2 = card.get("dimension_l2") or {}
    if l2:
        rows = [["二级维度", "题量", "得分", "说明"]]
        for key, val in sorted(l2.items()):
            rows.append([key, str(val.get("count", 0)), "%.2f" % val.get("score", 0),
                         "" if val.get("enough") else "样本不足（<3），不参与一级聚合"])
        parts.append('<h4 class="sub">二级维度明细</h4>')
        parts.append(render_table(rows))

    dist = card.get("score_distribution")
    if dist:
        parts.append('<h4 class="sub">题目分分布</h4>')
        parts.append(bar_chart([(k, v, "") for k, v in dist.items()]))

    missed = card.get("missed_top") or []
    if missed:
        rows = [["题号", "维度", "采分点", "分值", "未命中原因"]]
        for m in missed:
            rows.append([m.get("case_id", ""), m.get("dimension", ""), m.get("point_id", ""),
                         str(m.get("points", "")), m.get("reason", "")])
        parts.append('<h4 class="sub">失分归因 TOP</h4>')
        parts.append(render_table(rows))

    if run.get("report_md"):
        body = re.sub(r"^#\s+.*$", "", run["report_md"], count=1, flags=re.M)
        parts.append('<h3 class="sec">评测报告全文</h3>')
        parts.append('<div class="md">%s</div>' % md_to_html(body))
    return "".join(parts)


def render_nav_links(current):
    items = [("index.html", "工作流介绍"), ("reports.html", "轮次报告")]
    return "".join('<a class="navlink %s" href="%s">%s</a>'
                   % ("on" if href == current else "", href, esc(label))
                   for href, label in items)


CSS = """
:root{
  --bg:#f4f6f8; --card:#fff; --line:#e4e7ec; --text:#101828; --muted:#667085;
  --pri:#2563eb; --ok:#059669; --warn:#d97706; --err:#dc2626;
  --radius:12px;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font-family:"PingFang SC","Microsoft YaHei","Inter",system-ui,sans-serif;font-size:14px;line-height:1.7;-webkit-font-smoothing:antialiased}
a{color:var(--pri);text-decoration:none}
a:hover{text-decoration:underline}
.topbar{position:sticky;top:0;z-index:30;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
  border-bottom:1px solid var(--line)}
.topbar .inner{max-width:1240px;margin:0 auto;padding:12px 24px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.brand{font-weight:700;letter-spacing:-.2px}
.brand span{color:var(--muted);font-weight:500;font-size:12px;margin-left:8px}
.navlinks{margin-left:auto;display:flex;gap:4px;background:#eef1f5;padding:4px;border-radius:999px}
.navlink{padding:6px 16px;border-radius:999px;color:var(--muted);font-size:13px}
.navlink.on{background:#fff;color:var(--text);box-shadow:0 1px 2px rgba(16,24,40,.08);font-weight:600}
.navlink:hover{text-decoration:none}
.wrap{max-width:1240px;margin:0 auto;padding:24px 24px 64px}
h1{font-size:24px;margin:0 0 6px;letter-spacing:-.4px}
h2{font-size:18px;margin:0 0 4px;letter-spacing:-.2px}
h3{font-size:15px;margin:28px 0 8px}
h4{font-size:14px;margin:18px 0 8px;color:var(--muted)}
.sub{color:var(--muted);font-size:13px;margin:0}
.hero{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:24px 26px;margin-bottom:16px}
.hero .hang{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start;justify-content:space-between}
.badges{display:flex;gap:8px;flex-wrap:wrap}
.badge{border:1px solid var(--line);color:var(--muted);padding:3px 10px;border-radius:999px;font-size:12px;white-space:nowrap;background:#fff}
.badge.warn{border-color:#fcd34d;background:#fffbeb;color:#92400e}
.badge.pri{border-color:#bfdbfe;background:#eff6ff;color:#1d4ed8}
.badge.sample{border-color:#fca5a5;background:#fef2f2;color:#b91c1c;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(168px,1fr));gap:12px;margin:16px 0}
.kpis.sm{margin:10px 0;gap:10px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px}
.kpi .k{font-size:12px;color:var(--muted)}
.kpi .v{font-size:26px;font-weight:680;letter-spacing:-.6px;line-height:1.25;margin-top:2px;font-variant-numeric:tabular-nums}
.kpi .d{font-size:12px;color:var(--muted)}
.kpi.hero .v{color:var(--pri)}
.kpi.pass .v{color:var(--ok)} .kpi.warn .v{color:var(--warn)}
.kpi.fail .v,.kpi.err .v{color:var(--err)}
.layout{display:grid;grid-template-columns:210px 1fr;gap:20px;align-items:start}
@media(max-width:960px){.layout{grid-template-columns:1fr}.sidenav{display:none}}
.sidenav{position:sticky;top:74px;background:var(--card);border:1px solid var(--line);
  border-radius:var(--radius);padding:12px}
.sidenav .t{font-size:11px;color:var(--muted);padding:0 8px 8px;letter-spacing:.6px}
.sidenav a{display:block;padding:6px 8px;border-radius:8px;color:var(--muted);font-size:13px;margin-bottom:2px}
.sidenav a:hover{background:#f2f4f7;color:var(--text);text-decoration:none}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:20px 22px;margin-bottom:16px}
.card>p:first-child,.card>ul:first-child{margin-top:0}
.md h3:first-child{margin-top:0}
.md blockquote{margin:12px 0;padding:10px 14px;border-left:3px solid #93c5fd;background:#f8fafc;border-radius:0 8px 8px 0;color:#334155;font-size:13px}
.md ul,.md ol{padding-left:20px}
.md li{margin:3px 0}
code{font-family:"JetBrains Mono","Cascadia Code",Consolas,monospace;font-size:12.5px;background:#f2f4f7;padding:1px 5px;border-radius:5px}
pre.code{background:#0f172a;color:#e2e8f0;border-radius:10px;padding:14px 16px;overflow-x:auto;
  font-family:"JetBrains Mono","Cascadia Code",Consolas,monospace;font-size:12.5px;line-height:1.65;margin:10px 0}
pre.code code{background:none;color:inherit;padding:0;font-size:inherit}
pre.cmd{background:#f8fafc;color:#1e293b;border:1px solid var(--line)}
pre.cmd code{color:inherit}
.pipeline{list-style:none;padding:0;margin:14px 0;display:grid;gap:12px;counter-reset:s}
.pipeline .step{display:flex;gap:12px;background:#fbfcfe;border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.step-num{flex:0 0 28px;height:28px;border-radius:8px;background:#eff6ff;color:#1d4ed8;
  display:flex;align-items:center;justify-content:center;font-weight:700;font-size:15px}
.step-num:empty{background:#f1f5f9;color:var(--muted)}
.step-body{flex:1;min-width:0}
.step-body h4{margin:2px 0 0;color:var(--text);font-size:14px}
.step-desc{margin:4px 0 0;color:var(--muted);font-size:13px}
.table-wrap{overflow-x:auto;margin:10px 0}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--muted);font-weight:600;white-space:nowrap;background:#fafbfc}
tbody tr:hover{background:#fafbfc}
ul.checklist{list-style:none;padding:0;margin:8px 0}
ul.checklist li{display:flex;gap:8px;align-items:flex-start;margin:4px 0}
ul.checklist .box{flex:0 0 18px;height:18px;border:1px solid #cbd5e1;border-radius:5px;
  display:flex;align-items:center;justify-content:center;font-size:12px;color:#fff;background:#fff}
ul.checklist li.done .box{background:var(--ok);border-color:var(--ok)}
.bars{display:grid;gap:8px;margin:8px 0 14px}
.bar{display:grid;grid-template-columns:120px 1fr 76px;align-items:center;gap:10px;font-size:13px}
.bar-l{color:var(--text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar-t{background:#eef1f5;border-radius:999px;height:10px;overflow:hidden}
.bar-f{display:block;height:100%;border-radius:999px;background:var(--pri)}
.bar-f.ok{background:var(--ok)} .bar-f.warn{background:var(--warn)} .bar-f.bad{background:var(--err)}
.bar-v{text-align:right;color:var(--muted);font-variant-numeric:tabular-nums}
.hbar{display:flex;height:12px;border-radius:999px;overflow:hidden;background:#eef1f5;margin:10px 0 8px}
.hbar .seg{display:block;height:100%}
.hbar .seg.pass{background:var(--ok)} .hbar .seg.warn{background:var(--warn)}
.hbar .seg.fail{background:#f59e0b} .hbar .seg.err{background:var(--err)}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--muted)}
.legend .lg:before{content:"";display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:middle}
.legend .lg.pass:before{background:var(--ok)} .legend .lg.warn:before{background:var(--warn)}
.legend .lg.fail:before{background:#f59e0b} .legend .lg.err:before{background:var(--err)}
.note{color:var(--muted);font-size:12.5px;margin:8px 0}
.alert{border-radius:8px;padding:8px 12px;font-size:13px;margin:10px 0}
.alert.bad{background:#fef2f2;border:1px solid #fecaca;color:#991b1b}
.alert.warn{background:#fffbeb;border:1px solid #fcd34d;color:#92400e}
.runs{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin-bottom:18px}
.runcard{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:14px 16px;cursor:pointer;transition:.15s}
.runcard:hover{border-color:#c7d5ea;box-shadow:0 2px 8px rgba(16,24,40,.06)}
.runcard.on{border-color:var(--pri);box-shadow:0 0 0 3px rgba(37,99,235,.12)}
.runcard .rid{font-weight:650;font-size:14px;word-break:break-all}
.runcard .meta{color:var(--muted);font-size:12px;margin-top:2px}
.runcard .row{display:flex;gap:8px;align-items:baseline;margin-top:8px}
.runcard .score{font-size:20px;font-weight:680;letter-spacing:-.4px}
.runcard .grade{font-size:12px;color:var(--muted)}
.runpanel{display:none}
.runpanel.on{display:block}
.empty{background:var(--card);border:1px dashed #cbd5e1;border-radius:var(--radius);padding:36px 26px;text-align:center;color:var(--muted)}
.empty h3{margin:0 0 6px;color:var(--text)}
footer{margin-top:26px;padding-top:16px;border-top:1px solid var(--line);color:var(--muted);font-size:12px}
footer code{background:#eef1f5}
.sync{background:#f8fafc;border:1px solid var(--line);border-left:3px solid var(--pri);border-radius:0 10px 10px 0}
hr.rule{border:0;border-top:1px solid var(--line);margin:18px 0}
"""


def page(title, current, body):
    """__SCRIPT__ 与 __FOOTER__ 由 main 统一填充"""
    return TEMPLATE.replace("__TITLE__", esc(title)) \
        .replace("__NAV__", render_nav_links(current)) \
        .replace("__BODY__", body) \
        .replace("__CSS__", CSS)


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body>
<div class="topbar"><div class="inner">
  <div class="brand">智多星 E2E 自动化测试<span>工作流与轮次报告看板</span></div>
  <nav class="navlinks">__NAV__</nav>
</div></div>
<div class="wrap">
__BODY__
<footer>
  本页面由 <code>__SCRIPT__</code> 从工作区真实文件自动生成，请勿手工编辑 HTML。<br/>
  __FOOTER__
</footer>
</div>
<script>
document.querySelectorAll('.runcard').forEach(function (el) {
  el.addEventListener('click', function () {
    var target = el.getAttribute('data-target');
    document.querySelectorAll('.runcard').forEach(function (x) { x.classList.remove('on'); });
    document.querySelectorAll('.runpanel').forEach(function (x) { x.classList.remove('on'); });
    el.classList.add('on');
    var panel = document.getElementById(target);
    if (panel) { panel.classList.add('on'); }
  });
});
</script>
</body>
</html>
"""


def build_index(root, cases, checklist_html, done_cnt, total_cnt, runs, readme_sha):
    sections = split_sections(read_text(os.path.join(root, "README.md")))
    nav_items, sec_html = [], []
    for idx, (title, body) in enumerate(sections):
        anchor = "sec-%d" % idx
        nav_items.append('<a href="#%s">%s</a>' % (anchor, esc(title)))
        sec_html.append('<section class="card" id="%s"><h2>%s</h2><div class="md">%s</div></section>'
                        % (anchor, esc(title), body))

    case_count = sum(c["count"] for c in cases)
    scored_runs = [r for r in runs if (r.get("scorecard") or {}).get("total_score") is not None]
    last = scored_runs[0] if scored_runs else None
    last_score = last["scorecard"]["total_score"] if last else "—"
    last_grade = last["scorecard"].get("grade", "—") if last else "—"
    material_state = "%d / %d 项到位" % (done_cnt, total_cnt) if total_cnt else "待登记"
    if total_cnt and done_cnt == total_cnt:
        material_tone = "hero"
    elif done_cnt:
        material_tone = "warn"
    else:
        material_tone = "err"

    kpis = ('<div class="kpis">%s%s%s%s%s%s</div>'
            % (kpi(len(cases), "可用用例集", "已构建且通过校验"),
               kpi(case_count, "用例总数", "题面与答案键分离"),
               kpi(len(runs), "执行轮次", "含已完成执行与已判分"),
               kpi(last_score, "最近一轮总分", "%s ｜ 等权临时口径" % last_grade, "hero"),
               kpi(material_state, "材料到位", "见「材料清单」章节", material_tone),
               kpi("等权 / 待定", "评分口径", "红线机制未启用", "warn")))

    hero = ('<div class="hero"><div class="hang"><div>'
            '<h1>智多星 E2E 自动化测试工作流</h1>'
            '<p class="sub">把已冻结的题库自动喂给智多星平台：跑完 · 抓回 · 判分 · 出报告，全程可复跑、可跨版本对比。</p>'
            '</div><div class="badges">'
            '<span class="badge pri">数据源驱动 · 自动同步</span>'
            '<span class="badge warn">等权临时口径，权重待定</span>'
            '<span class="badge">红线机制未启用</span>'
            '<span class="badge">采分点制 · 满分 100</span>'
            '</div></div>%s</div>' % kpis)

    sync = ('<section class="card sync"><h2>本页如何与工作流保持同步</h2><div class="md">'
            '<p>本页不是手写的静态页：标题、章节、八步流水线、目录结构、材料清单全部由磁盘上的真实文件渲染而来。'
            '因此<strong>工作流怎么改，页面就怎么变</strong>，不存在两边说法不一致的情况。</p>'
            '<ol><li>改工作流本身 → 编辑 <code>06-自动化测试/README.md</code>、<code>90-过程文件/作业契约-*</code></li>'
            '<li>跑完一轮评测 → 产出 <code>03-执行产物/</code>、<code>04-判分结果/</code>、<code>05-报告与看板/</code></li>'
            '<li>重新生成页面 → <code>py -3 %s</code></li></ol>'
            '<p class="note">当前 README 指纹：<code>%s</code>。页脚指纹与此一致，即表示页面与本地文档同源。</p>'
            '</div></section>' % (esc(SCRIPT_NAME), esc(readme_sha)))

    material = ""
    if checklist_html:
        material = ('<section class="card" id="sec-material"><h2>材料清单与接入登记</h2>'
                    '<div class="md">%s</div></section>' % checklist_html)
        nav_items.append('<a href="#sec-material">材料清单</a>')

    sidenav = ('<aside class="sidenav"><div class="t">目录</div>%s'
               '<div class="t" style="margin-top:10px">跳转</div>'
               '<a href="reports.html">轮次报告 →</a></aside>' % "".join(nav_items))

    body = hero + '<div class="layout">' + sidenav + '<div>' + sync + "".join(sec_html) + material + '</div></div>'
    return page("智多星 E2E 自动化测试 · 工作流", "index.html", body)


def build_reports(runs, index_sha):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    if not runs:
        body = ('<div class="hero"><h1>轮次测试报告</h1>'
                '<p class="sub">每一次全量执行 + 判分回填后，本页会自动多出一轮记录。</p></div>'
                '<div class="empty"><h3>暂无执行记录</h3>'
                '<p>按以下顺序产出数据后，重新运行 <code>%s</code> 即可出现完整报告。</p>'
                '<ol style="text-align:left;display:inline-block;margin:10px auto 0">'
                '<li><code>e2e_build_cases.py</code> 构建用例集</li>'
                '<li><code>e2e_run.py --cases ... --smoke</code> 冒烟后再全量</li>'
                '<li><code>e2e_score.py prepare-review</code> → 判分回填</li>'
                '<li><code>e2e_score.py summarize</code> 出评分卡与评测报告</li>'
                '</ol></div>' % esc(SCRIPT_NAME))
        return page("轮次测试报告", "reports.html", body)

    cards, panels = [], []
    for idx, run in enumerate(runs):
        target = "runpanel-%d" % idx
        card_per_run = run.get("scorecard") or {}
        score = card_per_run.get("total_score")
        grade = card_per_run.get("grade") or "未出分"
        man = run.get("manifest") or {}
        meta = " · ".join(x for x in [man.get("agent_tag"), man.get("env"), man.get("caseset")] if x)
        sample_badge = '<span class="badge sample">样例 · 非真实执行</span><br/>' if run.get("sample") else ""
        cards.append(
            '<div class="runcard %s" data-target="%s">%s<div class="rid">%s</div>'
            '<div class="meta">%s</div><div class="row"><span class="score">%s</span>'
            '<span class="grade">%s</span></div></div>'
            % ("on" if idx == 0 else "", target, sample_badge, esc(run["id"]), esc(meta or "—"),
               esc(score if score is not None else "—"), esc(grade)))
        panels.append('<div class="runpanel %s" id="%s"><div class="card">%s</div></div>'
                      % ("on" if idx == 0 else "", target, render_run_panel(run)))

    latest = runs[0]
    latest_card = latest.get("scorecard") or {}
    total_exec = sum(r.get("execution", {}).get("total", 0) for r in runs)
    hero = ('<div class="hero"><div class="hang"><div>'
            '<h1>轮次测试报告</h1>'
            '<p class="sub">共 %d 轮 ｜ 累计执行 %d 条用例 ｜ 最近一轮 %s</p>'
            '</div><div class="badges">'
            '<span class="badge pri">全部数据来自 03/04/05 目录</span>'
            '<span class="badge warn">等权临时口径，权重待定</span>'
            '<span class="badge">红线机制未启用</span>'
            '</div></div>'
            '<div class="kpis">%s%s%s%s</div></div>'
            % (len(runs), total_exec, esc(latest["id"]),
               kpi(len(runs), "评测轮次", "按轮次倒序排列"),
               kpi(total_exec, "累计执行用例", "含 PASS/WARN/FAIL/ERROR"),
               kpi(latest_card.get("total_score") if latest_card.get("total_score") is not None else "—",
                   "最近一轮总分", latest_card.get("grade") or "未出分", "hero"),
               kpi(latest.get("execution", {}).get("p95_elapsed", "—"), "最近一轮 P95 耗时(s)", "执行稳定性指标")))

    body = hero + '<div class="runs">%s</div>%s' % ("".join(cards), "".join(panels))
    return page("智多星 E2E 自动化测试 · 轮次报告", "reports.html", body)


def main():
    ap = argparse.ArgumentParser(description="可视化报告站点生成器")
    ap.add_argument("--root", help="06-自动化测试 目录路径")
    ap.add_argument("--out-dir", help="输出目录，默认 <root>/05-报告与看板")
    ap.add_argument("--demo", action="store_true", help="附带一条样例轮次用于预览版面")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    root = args.root or os.path.normpath(os.path.join(here, "..", "06-自动化测试"))
    out_dir = args.out_dir or os.path.join(root, "05-报告与看板")
    if not os.path.isdir(root):
        raise SystemExit("[错误] 目录不存在：%s" % root)
    os.makedirs(out_dir, exist_ok=True)

    readme = os.path.join(root, "README.md")
    if not os.path.isfile(readme):
        raise SystemExit("[错误] 缺少工作流主文档：%s" % readme)
    readme_sha = sha256_of(readme)[:12]

    cases = collect_cases(root)
    checklist_html, done_cnt, total_cnt = collect_checklist(root)
    runs = collect_runs(root)
    demo_names = set()
    if args.demo:
        sample = demo_run()
        runs.insert(0, sample)
        demo_names.add(sample["id"])

    index_html = build_index(root, cases, checklist_html, done_cnt, total_cnt, runs, readme_sha)
    reports_html = build_reports(runs, readme_sha)

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    footer = ("生成时间 %s ｜ 数据源 <code>README.md</code> 指纹 <code>%s</code> ｜ "
              "用例集 %d 个 ｜ 轮次 %d 个%s"
              % (now, readme_sha, len(cases), len(runs),
                 " ｜ 含样例轮次（非真实执行）" if demo_names else ""))
    for name, content in (("index.html", index_html), ("reports.html", reports_html)):
        filled = content.replace("__SCRIPT__", esc(SCRIPT_NAME)).replace("__FOOTER__", footer)
        path = os.path.join(out_dir, name)
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(filled)
        print("[完成] %s（%.1f KB）" % (path, os.path.getsize(path) / 1024))
    print("[提示] 工作流或评测数据变动后，重跑本脚本即可同步页面。")


if __name__ == "__main__":
    main()
