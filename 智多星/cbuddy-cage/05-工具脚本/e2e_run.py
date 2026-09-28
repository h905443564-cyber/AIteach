#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动化评测执行器：把用例集喂给智多星，全链路跑完并落盘证据。

依赖：allinpay-zdx-agent Skill 的 scripts/zdx_chat.py（自动探测，可用 --skill-scripts 指定）

输出：
  03-执行产物/run-<时间戳>/
    ├─ manifest.json    运行参数指纹（跨版本可比性凭据）
    ├─ records.jsonl    每条用例的执行结果（不含答案键）
    └─ raw/             原始响应（--dump 时才有）

用法：
  py -3 e2e_run.py --cases caseset.jsonl --dry-run                 # 不联网，看将要发什么
  py -3 e2e_run.py --cases caseset.jsonl --smoke                   # 冒烟 3 条，必须先过
  py -3 e2e_run.py --cases caseset.jsonl --tag "ZDX-v2.4" --dump   # 全量
  py -3 e2e_run.py --cases caseset.jsonl --resume run-20260918_103000

状态：PASS=有实质回答 / WARN=疑似未取到数据 / FAIL=Tool 命中但业务侧失败 / ERROR=请求失败
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

FAIL_PATTERNS = [
    "调用异常", "执行异常", "请稍后再试", "系统异常", "服务异常", "内部错误",
    "接口异常", "请求失败", "网络异常", "No ToolCallback",
]
WARN_PATTERNS = [
    "未查询到", "没有查询到", "无法查询", "查询不到", "查不到", "暂不支持", "不支持该",
    "没有权限", "无权", "未提供", "请提供", "缺少", "未能获取", "获取失败", "暂未收录",
]
PLATFORM_HINTS = [
    ("收付通(SFT)", ["收付通", "inner_sft", "sftcfg", "sftacct", "sfttrx"]),
    ("收银宝(SYB)", ["收银宝", "inner_syb", "sybcfg", "sybacct", "sybtrx"]),
]
TOOL_RE = re.compile(r"\b(?:inner_[a-z]+_[a-z0-9_]+|(?:sft|syb)_[a-z0-9_]+)\b", re.I)


def load_zdx_chat(skill_scripts):
    candidates = []
    if skill_scripts:
        candidates.append(skill_scripts)
    candidates.append(os.path.join(os.path.expanduser("~"), ".codebuddy", "skills",
                                   "zdx-agent-skill", "scripts"))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.normpath(os.path.join(here, "..", "..", "skills", "zdx-agent-skill", "scripts")))
    for c in candidates:
        if c and os.path.isfile(os.path.join(c, "zdx_chat.py")):
            sys.path.insert(0, c)
            import zdx_chat  # noqa: E402
            return zdx_chat, c
    raise SystemExit(
        "[依赖缺失] 未找到 allinpay-zdx-agent Skill 的 zdx_chat.py。\n"
        "请用 --skill-scripts 指定其 scripts 目录，例如：\n"
        r"  --skill-scripts C:\Users\<你>\.codebuddy\skills\zdx-agent-skill\scripts"
    )


def read_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fp:
        for line in fp:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compose_prompt(case):
    ctx = (case.get("context") or "").strip()
    q = (case.get("question") or "").strip()
    return (ctx + "\n\n" + q).strip() if ctx else q


def detect_platform(answer):
    hits = []
    for name, keys in PLATFORM_HINTS:
        if any(k.lower() in answer.lower() for k in keys):
            hits.append(name)
    return hits


def judge_status(http_status, answer, error):
    if error or http_status != 200 or not (answer or "").strip():
        return "ERROR", error or ("HTTP %s" % http_status if http_status != 200 else "空回答")
    for p in FAIL_PATTERNS:
        if p in answer:
            return "FAIL", "命中业务侧失败特征词：%s" % p
    for p in WARN_PATTERNS:
        if p in answer:
            return "WARN", "命中疑似未取数特征词：%s" % p
    return "PASS", ""


def run_case(zdx_chat, cfg, case, timeout, dump_dir):
    prompt = compose_prompt(case)
    payload = zdx_chat.build_payload(cfg, prompt, stream=False)
    result = zdx_chat.http_post_json(cfg, payload)
    raw = result.get("raw", "")
    http_status = result.get("http_status", 0)
    elapsed = round(result.get("elapsed", 0), 2)
    error = result.get("error", "")
    answer, conversationid = "", ""
    try:
        resp = json.loads(raw)
        answer = zdx_chat.extract_answer(resp)
        conversationid = resp.get("conversationid", "")
    except Exception:
        if raw:
            answer = "[非JSON响应] " + raw[:200]
    if not error and http_status != 200:
        error = "HTTP %s：%s" % (http_status, raw[:200])

    status, reason = judge_status(http_status, answer, error)
    detected = detect_platform(answer)
    expect_platform = (case.get("expect") or {}).get("expect_platform") or case.get("platform_hint") or ""
    if expect_platform:
        matched = expect_platform in detected
    else:
        matched = None

    raw_file = ""
    if dump_dir:
        raw_file = os.path.join(dump_dir, "%s.json" % re.sub(r"[^\w.\-]", "_", case["case_id"]))
        with open(raw_file, "w", encoding="utf-8") as fp:
            json.dump({"request": payload, "http_status": http_status, "raw": raw},
                      fp, ensure_ascii=False, indent=2)
        raw_file = os.path.basename(raw_file)

    return {
        "case_id": case.get("case_id"),
        "seq": case.get("seq"),
        "repeat_index": 0,
        "driver": case.get("driver", "zdx_api"),
        "asked_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "http_status": http_status,
        "elapsed": elapsed,
        "status": status,
        "status_reason": reason,
        "answer": answer,
        "answer_len": len(answer or ""),
        "conversationid": conversationid,
        "platform_detected": detected,
        "platform_expect": expect_platform or None,
        "platform_matched": matched,
        "tool_names": sorted(set(TOOL_RE.findall(answer or "")))[:10],
        "error": error,
        "raw_file": raw_file,
    }


def write_manifest(path, run_id, cases_path, cfg, cases, args, started_at):
    userid = cfg.get("userid", "") or ""
    manifest = {
        "run_id": run_id,
        "caseset": os.path.basename(cases_path),
        "caseset_sha256": sha256_file(cases_path),
        "driver": args.driver_override or (cases[0].get("driver") if cases else "zdx_api"),
        "env": cfg.get("env"),
        "base_url": cfg.get("base_url"),
        "agent_tag": args.tag or "",
        "params": {
            "model": "auto",
            "resGroupIds": cfg.get("res_group_ids"),
            "forInner": cfg.get("for_inner"),
            "userid_hash": hashlib.sha256(userid.encode("utf-8")).hexdigest()[:8] if userid else "",
            "timeout": cfg.get("timeout"),
            "sleep": args.sleep,
            "system_prompt": cfg.get("system") or None,
        },
        "total": len(cases),
        "started_at": started_at,
        "note": "同一次评测内参数恒定；跨版本对比前须核对 params 是否一致",
    }
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)
    return manifest


def main():
    ap = argparse.ArgumentParser(description="智多星 E2E 自动化评测执行器")
    ap.add_argument("--cases", required=True, help="用例集 jsonl")
    ap.add_argument("--out-dir", help="输出根目录，默认 ../06-自动化测试/03-执行产物")
    ap.add_argument("--run-id", help="指定 run 目录名（配合 --resume 续跑）")
    ap.add_argument("--resume", help="续跑指定 run 目录，跳过已成功用例")
    ap.add_argument("--env", choices=["test", "prod"])
    ap.add_argument("--tag", help="被测 Agent 版本标记，如 ZDX-v2.4")
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sleep", type=float, default=1.0, help="用例间隔秒数")
    ap.add_argument("--timeout", type=int)
    ap.add_argument("--dump", action="store_true", help="保存每条原始响应")
    ap.add_argument("--smoke", action="store_true", help="冒烟模式：只跑 3 条，首条 ERROR 即中止")
    ap.add_argument("--dry-run", action="store_true", help="只打印将要发送的内容，不联网")
    ap.add_argument("--driver", dest="driver_override", choices=["zdx_api", "ui"], help="覆盖用例内的 driver")
    ap.add_argument("--res-group-ids", help="知识组范围，默认沿用 zdx.env")
    ap.add_argument("--skill-scripts", help="zdx-agent-skill 的 scripts 目录")
    ap.add_argument("--env-file", help="zdx.env 路径")
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    default_out = os.path.normpath(os.path.join(here, "..", "06-自动化测试", "03-执行产物"))
    out_root = args.out_dir or default_out

    cases = read_jsonl(args.cases)
    cases = cases[args.start:]
    if args.limit:
        cases = cases[:args.limit]
    if args.smoke:
        cases = cases[:3]
    if not cases:
        raise SystemExit("[错误] 用例集为空或过滤后无用例")

    if args.driver_override:
        for c in cases:
            c["driver"] = args.driver_override

    if args.dry_run:
        print("[dry-run] 共 %d 条用例，以下为前 3 条将要发送的内容：\n" % len(cases))
        for c in cases[:3]:
            print("---- %s [%s/%s] ----" % (c.get("case_id"), c.get("dimension_l1"), c.get("dimension_l2")))
            print(compose_prompt(c))
            print()
        print("[dry-run] 未发送任何请求。")
        return

    for c in cases:
        if c.get("driver") == "ui":
            raise SystemExit("[错误] %s 的 driver=ui 尚未启用（需先提供页面地址与登录方式）" % c.get("case_id"))

    zdx_chat, skill_dir = load_zdx_chat(args.skill_scripts)
    print("[依赖] 已加载 %s" % skill_dir)

    cfg = zdx_chat.build_config(argparse.Namespace(
        env=args.env, base_url=None, api_key=None, userid=None, for_inner=None,
        res_group_ids=args.res_group_ids, timeout=args.timeout,
        api_path="/v1/chat/completions",
        env_file=args.env_file or zdx_chat.DEFAULT_ENV_FILE,
    ))
    cfg["system"] = None  # 评测不加 system，避免干扰平台固有编排

    if args.resume:
        run_dir = args.resume if os.path.isdir(args.resume) else os.path.join(out_root, args.resume)
        if not os.path.isdir(run_dir):
            raise SystemExit("[错误] 续跑目录不存在：%s" % args.resume)
        run_id = os.path.basename(run_dir)
        done, retry = {}, []
        rec_path = os.path.join(run_dir, "records.jsonl")
        if os.path.isfile(rec_path):
            for r in read_jsonl(rec_path):
                if r.get("status") == "ERROR":
                    retry.append(r.get("case_id"))
                else:
                    done[r.get("case_id")] = r
        cases = [c for c in cases if c.get("case_id") not in done]
        print("[续跑] %s：已完成 %d 条，本次重跑 ERROR %d 条，新增 %d 条"
              % (run_id, len(done), len(retry), len(cases)))
    else:
        run_id = args.run_id or ("run-" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
        run_dir = os.path.join(out_root, run_id)
        os.makedirs(run_dir, exist_ok=True)

    dump_dir = os.path.join(run_dir, "raw") if args.dump else ""
    if dump_dir:
        os.makedirs(dump_dir, exist_ok=True)

    started_at = datetime.datetime.now().isoformat(timespec="seconds")
    write_manifest(os.path.join(run_dir, "manifest.json"), run_id, args.cases, cfg, cases, args, started_at)

    records_path = os.path.join(run_dir, "records.jsonl")
    print("[开始] %s：用例 %d 条，环境 %s，输出到 %s" % (run_id, len(cases), cfg["env"], run_dir))
    counts = Counter()
    with open(records_path, "a", encoding="utf-8") as fp:
        for idx, case in enumerate(cases, 1):
            rec = run_case(zdx_chat, cfg, case, cfg["timeout"], dump_dir)
            rec["run_id"] = run_id
            fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fp.flush()
            counts[rec["status"]] += 1
            print("[%d/%d] %s %s %.1fs %s" % (idx, len(cases), rec["case_id"], rec["status"],
                                              rec["elapsed"], rec["status_reason"]))
            if args.smoke and rec["status"] == "ERROR":
                print("[中止] 冒烟首条即 ERROR，多为鉴权/白名单/参数问题，请先排查再全量。")
                return
            if idx < len(cases) and args.sleep:
                time.sleep(args.sleep)

    print("[完成] %s｜PASS %d / WARN %d / FAIL %d / ERROR %d"
          % (run_id, counts["PASS"], counts["WARN"], counts["FAIL"], counts["ERROR"]))
    total = sum(counts.values())
    if total:
        if counts["ERROR"] / total > 0.2:
            print("[告警] ERROR 率 %.1f%% > 20%%：判为平台环境异常，本轮结果不作为版本结论。" % (counts["ERROR"] / total * 100))
        if counts["FAIL"] / total > 0.3:
            print("[告警] FAIL 率 %.1f%% > 30%%：业务侧大面积不可用，建议换时段补跑。" % (counts["FAIL"] / total * 100))


if __name__ == "__main__":
    main()
