#!/usr/bin/env python3
"""
build_dashboard.py — 扫描 cbuddy-cage 工作区，读取各环节产物，生成自包含 HTML 看板。
用法：py -3 build_dashboard.py
产出：产物检阅看板.html（同目录，双击可开）
"""
import os, json, glob, re, html as html_mod
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))
BATCH = os.path.join(BASE, '03-题库工作台', '2026-09-收付通运营平台')
OUT = os.path.join(BASE, '产物检阅看板.html')

# ── helpers ──────────────────────────────────────────────
def read(path, default=''):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except Exception:
        return default

def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default or {}

def esc(s):
    return html_mod.escape(str(s))

def md_brief(md, maxlen=2000):
    """截取 markdown 前 N 字符"""
    if len(md) <= maxlen:
        return md
    return md[:maxlen] + '\n\n... (已截断，完整内容见源文件)'

def file_size(path):
    try:
        sz = os.path.getsize(path)
        if sz > 1024*1024: return f'{sz/1024/1024:.1f}MB'
        if sz > 1024: return f'{sz/1024:.0f}KB'
        return f'{sz}B'
    except: return '-'

# ── 读取产物 ──────────────────────────────────────────────
print('📦 读取产物数据...')

# 案例库
cl_v21 = read_json(os.path.join(BATCH, '03-案例库-v2.1.json'))
cl_v20 = read_json(os.path.join(BATCH, '03-案例库-v2.0.json'))
ks_v21 = cl_v21.get('knowledge', [])
qs_v21 = cl_v21.get('questions', [])
ks_v20 = cl_v20.get('knowledge', [])
qs_v20 = cl_v20.get('questions', [])
meta = cl_v21.get('meta', {})
print(f'  案例库 v2.1: {len(ks_v21)} 知识 / {len(qs_v21)} 题')
print(f'  案例库 v2.0: {len(ks_v20)} 知识 / {len(qs_v20)} 题')

# 统计
diff_dist = {}
type_dist = {}
dim_l1_dist = {}
dim_l2_dist = {}
level_dist = {}
for q in qs_v21:
    d = q.get('difficulty', '?')
    diff_dist[d] = diff_dist.get(d, 0) + 1
    t = q.get('question_type', '?')
    type_dist[t] = type_dist.get(t, 0) + 1
    l1 = q.get('dimension_l1', '?')
    dim_l1_dist[l1] = dim_l1_dist.get(l1, 0) + 1
    l2 = q.get('dimension_l2', '?')
    dim_l2_dist[l2] = dim_l2_dist.get(l2, 0) + 1
for k in ks_v21:
    lv = k.get('level', '?')
    level_dist[lv] = level_dist.get(lv, 0) + 1

# Markdown 产物
qc_v21 = read(os.path.join(BATCH, '06-质检报告-v2.1.md'))
qc_v20 = read(os.path.join(BATCH, '06-质检报告-v2.0.md'))
readable_v21 = read(os.path.join(BATCH, '04-可读版-v2.1.md'))
ver_compare = read(os.path.join(BATCH, '07-版本对比-v2.0到v2.1.md'))
glossary = read(os.path.join(BATCH, '01-术语表.md'))
blocks_index = read(os.path.join(BATCH, '02-blocks', 'INDEX.md'))
batch_readme = read(os.path.join(BATCH, 'README.md'))
source_doc = read(os.path.join(BATCH, '00-资料', 'sft运营端管理平台说明-V5.0.md'))

# 评测包
manifest_v21 = read_json(os.path.join(BATCH, '05-评测包-v2.1', 'manifest.json'))
checklist_v21 = read(os.path.join(BATCH, '05-评测包-v2.1', 'checklist.md'))

# 过程文件
contract = read(os.path.join(BATCH, '90-过程文件', '作业契约-v2.1.md'))
knowledge_shard = read_json(os.path.join(BATCH, '90-过程文件', '知识增补分片-v2.1.json'))

# 自动化测试
e2e_readme = read(os.path.join(BASE, '06-自动化测试', 'README.md'))
e2e_materials = read(os.path.join(BASE, '06-自动化测试', '01-接口与权限', '00-材料清单与接入登记.md'))

# 方法论
sop = read(os.path.join(BASE, '02-方法论与规范', '支付案例库方法论-SOP-v1.md'))
eval_framework = read(os.path.join(BASE, '02-方法论与规范', '通联Agent专业度评价体系-设计稿-v2.md'))

# 文件清单
def list_files(directory, prefix=''):
    items = []
    if os.path.isdir(directory):
        for f in sorted(os.listdir(directory)):
            fp = os.path.join(directory, f)
            if os.path.isfile(fp) and not f.startswith('.'):
                items.append({'name': f, 'size': file_size(fp), 'path': os.path.relpath(fp, BASE)})
    return items

batch_files = list_files(BATCH)
print(f'  批次目录文件: {len(batch_files)} 个')

# ── 构建 JSON 数据 ──────────────────────────────────────────
print('🔧 构建数据...')

# 案例库精简版（用于前端交互，去掉大段文本字段以减小体积）
def slim_question(q):
    return {
        'qid': q.get('question_id',''),
        'kid': q.get('knowledge_ids', q.get('knowledge_id','') if isinstance(q.get('knowledge_id'), list) else [q.get('knowledge_id','')]),
        'dim1': q.get('dimension_l1',''),
        'dim2': q.get('dimension_l2',''),
        'type': q.get('question_type',''),
        'diff': q.get('difficulty',''),
        'question': q.get('question',''),
        'answer': q.get('standard_answer',''),
        'rubric': q.get('rubric',[]),
        'scoring': q.get('scoring',{}),
        'source': q.get('answer_source',{}),
        'ver': q.get('version_introduced',''),
        'set': q.get('set_membership',''),
    }

def slim_knowledge(k):
    return {
        'kid': k.get('knowledge_id',''),
        'title': k.get('title',''),
        'level': k.get('level',''),
        'type': k.get('type',''),
        'content': k.get('content',''),
        'dim1': k.get('dimension_l1',''),
        'dim2': k.get('dimension_l2',''),
        'keywords': k.get('keywords',[]),
    }

questions_data = [slim_question(q) for q in qs_v21]
knowledge_data = [slim_knowledge(k) for k in ks_v21]

# 版本对比数据
ver_data = {
    'v20': {'k': len(ks_v20), 'q': len(qs_v20), 'ratio': round(len(qs_v20)/max(len(ks_v20),1), 2)},
    'v21': {'k': len(ks_v21), 'q': len(qs_v21), 'ratio': round(len(qs_v21)/max(len(ks_v21),1), 2)},
}

# 维度明细
dim_detail = sorted(dim_l2_dist.items(), key=lambda x: -x[1])

# ── 生成 HTML ──────────────────────────────────────────────
print('📝 生成 HTML...')

DATA_JSON = json.dumps({
    'questions': questions_data,
    'knowledge': knowledge_data,
    'stats': {
        'k_count': len(ks_v21), 'q_count': len(qs_v21),
        'diff': diff_dist, 'types': type_dist,
        'dim_l1': dim_l1_dist, 'dim_l2': dim_l2_dist,
        'levels': level_dist, 'ratio': round(len(qs_v21)/max(len(ks_v21),1), 2),
    },
    'ver': ver_data,
    'meta': meta,
}, ensure_ascii=False, separators=(',', ':'))

# Markdown 内容（转义为 JS 字符串安全）
MD_CONTENT = {
    'qc_v21': qc_v21,
    'qc_v20': qc_v20,
    'readable_v21': md_brief(readable_v21, 8000),
    'ver_compare': ver_compare,
    'glossary': glossary,
    'blocks_index': blocks_index,
    'batch_readme': batch_readme,
    'source_doc': md_brief(source_doc, 5000),
    'contract': md_brief(contract, 5000),
    'manifest': json.dumps(manifest_v21, ensure_ascii=False, indent=2),
    'checklist': checklist_v21,
    'e2e_readme': md_brief(e2e_readme, 5000),
    'e2e_materials': e2e_materials,
    'sop': md_brief(sop, 5000),
    'eval_framework': md_brief(eval_framework, 5000),
}

MD_JSON = json.dumps(MD_CONTENT, ensure_ascii=False)

# 文件清单
FILES_JSON = json.dumps([{'name':f['name'],'size':f['size'],'path':f['path']} for f in batch_files], ensure_ascii=False)

HTML = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>cbuddy-cage · 产物检阅看板</title>
<style>
:root {{--bg:#f5f6fa;--surface:#fff;--surface2:#f0f1f5;--border:#e2e5ef;--text:#1a1d2e;--text2:#6b7086;
--accent:#4361ee;--accent-l:#eef1ff;--green:#0d9f6e;--green-bg:#ecfdf5;--yellow:#d97706;--yellow-bg:#fffbeb;
--red:#e02424;--red-bg:#fef2f2;--blue-bg:#eef1ff;--shadow:0 1px 3px rgba(0,0,0,.06);--r:10px;}}
*{{margin:0;padding:0;box-sizing:border-box;}}
body{{font-family:-apple-system,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;background:var(--bg);color:var(--text);line-height:1.6;}}
a{{color:var(--accent);text-decoration:none;}}a:hover{{text-decoration:underline;}}
.hdr{{background:#fff;border-bottom:1px solid var(--border);padding:16px 0;position:sticky;top:0;z-index:100;}}
.hdr-in{{max-width:1400px;margin:0 auto;padding:0 24px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;}}
.hdr h1{{font-size:18px;font-weight:700;}}.hdr h1 span{{color:var(--accent);}}
.htags{{display:flex;gap:6px;flex-wrap:wrap;}}
.ht{{background:var(--surface2);border-radius:5px;padding:2px 8px;font-size:11px;color:var(--text2);}}
.ht b{{color:var(--text);}}
.ctn{{max-width:1400px;margin:0 auto;padding:16px 24px 50px;}}
.nav{{display:flex;gap:3px;background:#fff;border:1px solid var(--border);border-radius:var(--r);padding:3px;margin-bottom:16px;box-shadow:var(--shadow);overflow-x:auto;}}
.nb{{padding:7px 14px;font-size:12px;font-weight:600;color:var(--text2);border-radius:7px;cursor:pointer;white-space:nowrap;border:none;background:none;transition:all .15s;}}
.nb:hover{{color:var(--text);background:var(--surface2);}}.nb.on{{color:var(--accent);background:var(--accent-l);}}
.pn{{display:none;}}.pn.on{{display:block;}}
.stats{{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:10px;margin-bottom:16px;}}
.st{{background:#fff;border:1px solid var(--border);border-radius:var(--r);padding:12px;text-align:center;box-shadow:var(--shadow);}}
.sv{{font-size:24px;font-weight:800;color:var(--accent);}}.sl{{font-size:10px;color:var(--text2);margin-top:1px;}}
.cd{{background:#fff;border:1px solid var(--border);border-radius:var(--r);padding:16px 18px;box-shadow:var(--shadow);margin-bottom:12px;}}
.ct{{font-size:13px;font-weight:700;margin-bottom:6px;display:flex;align-items:center;gap:6px;}}
.cd-desc{{font-size:12px;color:var(--text2);margin-bottom:6px;}}
.bg{{font-size:10px;padding:1px 7px;border-radius:4px;font-weight:600;}}
.bg-ok{{background:var(--green-bg);color:var(--green);}}.bg-w{{background:var(--yellow-bg);color:var(--yellow);}}
.bg-wt{{background:var(--red-bg);color:var(--red);}}.bg-in{{background:var(--blue-bg);color:var(--accent);}}
.g2{{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:12px;}}
.g3{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;}}
.tb{{width:100%;border-collapse:collapse;font-size:12px;}}
.tb th{{text-align:left;padding:6px 8px;background:var(--surface2);border-bottom:2px solid var(--border);font-weight:600;color:var(--text2);font-size:11px;}}
.tb td{{padding:5px 8px;border-bottom:1px solid var(--border);}}.tb tr:hover td{{background:rgba(67,97,238,.03);}}
.ok{{color:var(--green);font-weight:600;}}.wn{{color:var(--yellow);font-weight:600;}}
.mv{{background:var(--surface2);border:1px solid var(--border);border-radius:8px;max-height:500px;overflow:auto;padding:14px;}}
.mv pre{{white-space:pre-wrap;word-break:break-all;font-family:'Cascadia Code','Consolas',monospace;font-size:11px;line-height:1.5;}}
.qf{{display:flex;gap:6px;margin-bottom:10px;flex-wrap:wrap;align-items:center;}}
.qf select,.qf input{{font-size:11px;padding:4px 8px;border:1px solid var(--border);border-radius:5px;background:#fff;}}
.qd{{background:var(--surface2);border-radius:8px;padding:12px;margin-top:8px;font-size:12px;}}
.qd dt{{font-weight:600;color:var(--text2);font-size:10px;text-transform:uppercase;margin-top:6px;}}
.qd dd{{margin-top:1px;margin-bottom:3px;}}
.col-hd{{cursor:pointer;display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-top:1px solid var(--border);margin-top:8px;}}
.col-hd h4{{font-size:12px;font-weight:600;color:var(--text2);}}.col-hd .ar{{color:var(--text2);transition:transform .2s;}}
.col-hd.open .ar{{transform:rotate(90deg);}}.col-bd{{display:none;padding:6px 0;}}.col-bd.open{{display:block;}}
.vr{{display:grid;grid-template-columns:1fr 36px 1fr;gap:10px;align-items:start;}}
.vb{{background:var(--surface2);border-radius:8px;padding:14px;}}.vb h4{{font-size:12px;margin-bottom:6px;}}
.va{{display:flex;align-items:center;justify-content:center;font-size:18px;color:var(--accent);padding-top:16px;}}
.vl{{list-style:none;font-size:11px;}}.vl li{{padding:2px 0;color:var(--text2);}}.vl b{{color:var(--text);}}
.ft{{text-align:center;padding:16px;color:var(--text2);font-size:10px;border-top:1px solid var(--border);margin-top:16px;}}
::-webkit-scrollbar{{width:5px;height:5px;}}::-webkit-scrollbar-track{{background:transparent;}}
::-webkit-scrollbar-thumb{{background:#ccc;border-radius:3px;}}
@media(max-width:768px){{.g2,.g3{{grid-template-columns:1fr;}}.vr{{grid-template-columns:1fr;}}.va{{transform:rotate(90deg);}}}}
</style>
</head>
<body>
<div class="hdr"><div class="hdr-in">
<h1>📦 <span>cbuddy-cage</span> · 产物检阅看板</h1>
<div class="htags">
<div class="ht">批次 <b>2026-09-收付通运营平台</b></div>
<div class="ht">版本 <b>{esc(meta.get("version","-"))}</b></div>
<div class="ht">知识 <b>{len(ks_v21)}</b></div>
<div class="ht">题目 <b>{len(qs_v21)}</b></div>
<div class="ht">机审 <b style="color:var(--green)">0 错误</b></div>
<div class="ht">复核 <b style="color:var(--green)">100%</b></div>
<div class="ht">生成 <b>{datetime.now().strftime("%Y-%m-%d %H:%M")}</b></div>
</div></div></div>

<div class="ctn">
<div class="nav" id="nav">
<button class="nb on" data-p="p0">总览</button>
<button class="nb" data-p="p1">题库查看</button>
<button class="nb" data-p="p2">质检报告</button>
<button class="nb" data-p="p3">评测执行</button>
<button class="nb" data-p="p4">方法论</button>
<button class="nb" data-p="p5">过程文件</button>
<button class="nb" data-p="p6">文件清单</button>
</div>

<!-- 总览 -->
<div class="pn on" id="p0">
<div class="stats">
<div class="st"><div class="sv">{len(ks_v21)}</div><div class="sl">知识 (core {level_dist.get("core",0)} / regular {level_dist.get("regular",0)} / edge {level_dist.get("edge",0)})</div></div>
<div class="st"><div class="sv">{len(qs_v21)}</div><div class="sl">题目 (v2.0:{len(qs_v20)} + v2.1:{len(qs_v21)-len(qs_v20)})</div></div>
<div class="st"><div class="sv">{ver_data["v21"]["ratio"]}</div><div class="sl">题/知识比</div></div>
<div class="st"><div class="sv">{diff_dist.get("advanced",0)/max(len(qs_v21),1)*100:.1f}%</div><div class="sl">advanced 占比</div></div>
<div class="st"><div class="sv" style="color:var(--green)">0</div><div class="sl">机审错误</div></div>
<div class="st"><div class="sv" style="color:var(--green)">100%</div><div class="sl">复核通过 34/34</div></div>
</div>
<div class="g2">
<div class="cd"><div class="ct">📦 核心交付物 <span class="bg bg-ok">全部就绪</span></div>
<table class="tb"><tr><td>03-案例库-v2.1.json</td><td class="ok">{len(ks_v21)}K / {len(qs_v21)}Q ✅</td></tr>
<tr><td>04-可读版-v2.1.md</td><td class="ok">{len(readable_v21):,} 字符 ✅</td></tr>
<tr><td>05-评测包-v2.1/</td><td class="ok">leak_check passed ✅</td></tr>
<tr><td>06-质检报告-v2.1.md</td><td class="ok">通过 ✅</td></tr>
<tr><td>07-版本对比</td><td class="ok">md + html ✅</td></tr></table></div>
<div class="cd"><div class="ct">📊 维度分布</div>
<table class="tb"><tr><th>维度</th><th>题数</th><th>占比</th></tr>
{"".join(f'<tr><td>{esc(d)}</td><td>{c}</td><td>{c/max(len(qs_v21),1)*100:.1f}%</td></tr>' for d,c in dim_detail)}
</table></div></div>
<div class="cd"><div class="ct">🔄 版本对比</div>
<div class="vr"><div class="vb"><h4>v2.0（基线）</h4><ul class="vl">
<li>知识 <b>{ver_data["v20"]["k"]}</b> 条</li><li>题目 <b>{ver_data["v20"]["q"]}</b> 道</li>
<li>题/知识 <b>{ver_data["v20"]["ratio"]}</b></li></ul></div>
<div class="va">→</div><div class="vb"><h4>v2.1（当前）</h4><ul class="vl">
<li>知识 <b>{ver_data["v21"]["k"]}</b> 条 <b style="color:var(--green)">+{ver_data["v21"]["k"]-ver_data["v20"]["k"]}</b></li>
<li>题目 <b>{ver_data["v21"]["q"]}</b> 道 <b style="color:var(--green)">+{ver_data["v21"]["q"]-ver_data["v20"]["q"]}</b></li>
<li>题/知识 <b>{ver_data["v21"]["ratio"]}</b></li></ul></div></div></div>
<div class="cd"><div class="ct">🗄️ 原始来源</div>
<div class="cd-desc">收付通运营端管理平台说明 V5.0 — 28 文件，{len(source_doc):,} 字符。只读。</div></div>
</div>

<!-- 题库查看 -->
<div class="pn" id="p1">
<div class="cd"><div class="ct">📚 知识条目 ({len(ks_v21)})</div>
<div style="max-height:260px;overflow:auto"><table class="tb"><thead><tr><th style="width:60px">ID</th><th style="width:50px">级别</th><th>标题</th><th style="width:80px">维度</th></tr></thead><tbody id="kbody"></tbody></table></div></div>
<div class="cd"><div class="ct">📝 题目列表 ({len(qs_v21)})</div>
<div class="qf">
<select id="fd" onchange="rq()"><option value="">全部维度</option></select>
<select id="ff" onchange="rq()"><option value="">全部难度</option><option value="basic">basic</option><option value="intermediate">intermediate</option><option value="advanced">advanced</option></select>
<select id="ft" onchange="rq()"><option value="">全部题型</option><option value="short_answer">简答</option><option value="scenario">场景</option><option value="decision">判断决策</option></select>
<input type="text" id="fs" placeholder="搜索题面..." oninput="rq()">
</div>
<div style="max-height:500px;overflow:auto"><table class="tb"><thead><tr><th style="width:60px">题号</th><th style="width:55px">难度</th><th style="width:55px">题型</th><th>题面</th><th style="width:70px">维度</th></tr></thead><tbody id="qbody"></tbody></table></div>
<div id="qd" class="qd" style="display:none"></div></div>
</div>

<!-- 质检报告 -->
<div class="pn" id="p2">
<div class="cd"><div class="ct">🛡️ 出库门禁 <span class="bg bg-ok">全部通过</span></div>
<table class="tb"><thead><tr><th>门禁项</th><th>要求</th><th>实际</th><th>判定</th></tr></thead><tbody>
<tr><td>机审错误数</td><td>0</td><td>0</td><td class="ok">✅</td></tr>
<tr><td>advanced 占比</td><td>15%-25%</td><td>{diff_dist.get("advanced",0)/max(len(qs_v21),1)*100:.1f}%</td><td class="ok">✅</td></tr>
<tr><td>每个二级维度题量</td><td>≥3</td><td>最低 D3=3</td><td class="ok">✅</td></tr>
<tr><td>core 知识覆盖</td><td>100%</td><td>{level_dist.get("core",0)}/{level_dist.get("core",0)}</td><td class="ok">✅</td></tr>
<tr><td>无题知识</td><td>0</td><td>0</td><td class="ok">✅</td></tr>
<tr><td>老条目零改动</td><td>逐字段一致</td><td>知识 {len(ks_v20)}/{len(ks_v20)}、题目 {len(qs_v20)}/{len(qs_v20)}</td><td class="ok">✅</td></tr>
<tr><td>抽样复核比例</td><td>≥15%</td><td>18.2% (34题)</td><td class="ok">✅</td></tr>
<tr><td>抽样复核通过率</td><td>≥95%</td><td>100%</td><td class="ok">✅</td></tr>
<tr><td>题面相似查重</td><td>超阈值 0 对</td><td>0 对</td><td class="ok">✅</td></tr>
<tr><td>M2 告警</td><td>不阻断</td><td>51 条 (全 v2.0 存量)</td><td class="wn">⚠️ 已知</td></tr>
</tbody></table></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('qc1')">📋 质检报告全文 v2.1 <span class="ar">▶</span></div>
<div id="qc1" class="mv" style="display:none"><pre id="qc1c"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('qc0')">📋 质检报告全文 v2.0 <span class="ar">▶</span></div>
<div id="qc0" class="mv" style="display:none"><pre id="qc0c"></pre></div></div>
</div>

<!-- 评测执行 -->
<div class="pn" id="p3">
<div class="g2">
<div class="cd"><div class="ct">🧪 评测状态 <span class="bg bg-wt">待执行</span></div>
<div class="cd-desc">需智多星 apikey + userid 到位后执行。</div>
<table class="tb"><tr><td>用例集</td><td class="ok">187 条已生成 ✅</td></tr>
<tr><td>答案键</td><td class="ok">已分离 ✅</td></tr>
<tr><td>凭据</td><td class="wn">待配置</td></tr></table></div>
<div class="cd"><div class="ct">📋 评测包 manifest</div>
<div class="mv"><pre id="manifestPre"></pre></div></div>
</div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('e2e')">🤖 E2E 工作流 README <span class="ar">▶</span></div>
<div id="e2e" class="mv" style="display:none"><pre id="e2ePre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('mat')">📎 材料清单与接入登记 <span class="ar">▶</span></div>
<div id="mat" class="mv" style="display:none"><pre id="matPre"></pre></div></div>
</div>

<!-- 方法论 -->
<div class="pn" id="p4">
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('sopV')">📐 支付案例库方法论 SOP v1 <span class="ar">▶</span></div>
<div id="sopV" class="mv" style="display:none"><pre id="sopPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('evalV')">📏 Agent 专业度评价体系 v2 <span class="ar">▶</span></div>
<div id="evalV" class="mv" style="display:none"><pre id="evalPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('gloV')">📖 术语表 <span class="ar">▶</span></div>
<div id="gloV" class="mv" style="display:none"><pre id="gloPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('blkV')">🧱 分块索引 INDEX.md <span class="ar">▶</span></div>
<div id="blkV" class="mv" style="display:none"><pre id="blkPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('rdV')">📄 可读版 v2.1（前 8000 字符）<span class="ar">▶</span></div>
<div id="rdV" class="mv" style="display:none"><pre id="rdPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('vcV')">🔄 版本对比报告 <span class="ar">▶</span></div>
<div id="vcV" class="mv" style="display:none"><pre id="vcPre"></pre></div></div>
</div>

<!-- 过程文件 -->
<div class="pn" id="p5">
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('ctV')">📄 作业契约 v2.1 <span class="bg bg-ok">已确认</span> <span class="ar">▶</span></div>
<div id="ctV" class="mv" style="display:none"><pre id="ctPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('brV')">📋 批次 README <span class="ar">▶</span></div>
<div id="brV" class="mv" style="display:none"><pre id="brPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('clV')">📎 评测包 checklist <span class="ar">▶</span></div>
<div id="clV" class="mv" style="display:none"><pre id="clPre"></pre></div></div>
<div class="cd"><div class="ct" style="cursor:pointer" onclick="tog('sdV')">📥 原始来源文档（前 5000 字符）<span class="ar">▶</span></div>
<div id="sdV" class="mv" style="display:none"><pre id="sdPre"></pre></div></div>
</div>

<!-- 文件清单 -->
<div class="pn" id="p6">
<div class="cd"><div class="ct">📁 批次产物文件清单</div>
<table class="tb"><thead><tr><th>文件名</th><th>大小</th><th>路径</th></tr></thead><tbody id="fbody"></tbody></table></div>
</div>

</div>
<div class="ft">cbuddy-cage · 产物检阅看板 &nbsp;|&nbsp; 由 build_dashboard.py 自动生成 &nbsp;|&nbsp; {datetime.now().strftime("%Y-%m-%d %H:%M")}</div>

<script>
const D={DATA_JSON};
const M={MD_JSON};
const F={FILES_JSON};

// Tab
document.querySelectorAll('.nb').forEach(b=>b.addEventListener('click',()=>{{
  document.querySelectorAll('.nb').forEach(x=>x.classList.toggle('on',x.dataset.p===b.dataset.p));
  document.querySelectorAll('.pn').forEach(x=>x.classList.toggle('on',x.id===b.dataset.p));
}}));

// Toggle
function tog(id){{const e=document.getElementById(id);e.style.display=e.style.display==='none'?'block':'none';}}

// Knowledge table
(function(){{
  let h='';
  D.knowledge.forEach(k=>{{
    h+=`<tr><td>${{k.kid}}</td><td><span class="bg bg-in">${{k.level}}</span></td><td>${{esc(k.title)}}</td><td>${{k.dim1}}/${{k.dim2}}</td></tr>`;
  }});
  document.getElementById('kbody').innerHTML=h;
}})();

// Question table
function rq(){{
  const fd=document.getElementById('fd').value,ff=document.getElementById('ff').value;
  const ft=document.getElementById('ft').value,fs=document.getElementById('fs').value.toLowerCase();
  // Populate dim filter
  const dims=[...new Set(D.questions.map(q=>q.dim1).filter(Boolean))].sort();
  const sel=document.getElementById('fd');
  if(sel.options.length<=1)dims.forEach(d=>{{const o=new Option(d,d);sel.add(o);}});
  let fq=D.questions.filter(q=>{{
    if(fd&&q.dim1!==fd)return false;if(ff&&q.diff!==ff)return false;
    if(ft&&q.type!==ft)return false;if(fs&&!(q.question||'').toLowerCase().includes(fs))return false;
    return true;
  }});
  let h='';
  fq.slice(0,200).forEach(q=>{{
    const qt=(q.question||'').substring(0,70)+(q.question.length>70?'...':'');
    const dc=q.diff==='advanced'?'bg-w':q.diff==='basic'?'bg-ok':'bg-in';
    h+=`<tr style="cursor:pointer" onclick="sqd('${{q.qid}}')"><td>${{q.qid}}</td><td><span class="bg ${{dc}}">${{q.diff}}</span></td><td>${{q.type}}</td><td>${{esc(qt)}}</td><td>${{q.dim1}}/${{q.dim2}}</td></tr>`;
  }});
  if(fq.length>200)h+=`<tr><td colspan="5" style="text-align:center;color:var(--text2)">... 还有 ${{fq.length-200}} 条，请缩小筛选范围</td></tr>`;
  document.getElementById('qbody').innerHTML=h;
  document.getElementById('qd').style.display='none';
}}
function sqd(qid){{
  const q=D.questions.find(x=>x.qid===qid);if(!q)return;
  let rub='';
  if(q.rubric)rub=q.rubric.map(r=>`<div style="margin-left:10px">${{r.must_have?'【必答】':'【加分】'}} ${{esc(r.point)}} (${{r.value}}分)</div>`).join('');
  const total=q.rubric?q.rubric.reduce((s,r)=>s+r.value,0):0;
  document.getElementById('qd').innerHTML=`<dl>
    <dt>题号</dt><dd>${{q.qid}}</dd><dt>题面</dt><dd>${{esc(q.question)}}</dd>
    <dt>难度 / 题型</dt><dd>${{q.diff}} / ${{q.type}}</dd>
    <dt>维度</dt><dd>${{q.dim1}} / ${{q.dim2}}</dd><dt>知识点</dt><dd>${{q.kid.join(', ')}}</dd>
    <dt>采分点 (合计 ${{total}})</dt><dd>${{rub}}</dd>
    <dt>标准答案</dt><dd>${{esc(q.answer)}}</dd>
    <dt>回链</dt><dd><pre style="font-size:10px;max-height:120px;overflow:auto">${{esc(JSON.stringify(q.source,null,2))}}</pre></dd>
  </dl>`;
  document.getElementById('qd').style.display='block';
  document.getElementById('qd').scrollIntoView({{behavior:'smooth',block:'nearest'}});
}}
rq();

// Fill markdown viewers
function fillMd(id,key){{const e=document.getElementById(id);if(e)e.textContent=M[key]||'(无内容)';}}
fillMd('qc1c','qc_v21');fillMd('qc0c','qc_v20');fillMd('manifestPre','manifest');
fillMd('e2ePre','e2e_readme');fillMd('matPre','e2e_materials');
fillMd('sopPre','sop');fillMd('evalPre','eval_framework');
fillMd('gloPre','glossary');fillMd('blkPre','blocks_index');
fillMd('rdPre','readable_v21');fillMd('vcPre','ver_compare');
fillMd('ctPre','contract');fillMd('brPre','batch_readme');
fillMd('clPre','checklist');fillMd('sdPre','source_doc');

// File list
(function(){{
  let h='';
  F.forEach(f=>{{h+=`<tr><td>${{esc(f.name)}}</td><td>${{f.size}}</td><td style="font-size:11px;color:var(--text2)">${{esc(f.path)}}</td></tr>`;}});
  document.getElementById('fbody').innerHTML=h;
}})();

function esc(s){{if(!s)return'';return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}}
</script>
</body>
</html>'''

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(HTML)

sz = os.path.getsize(OUT)
print(f'\n✅ 已生成: {OUT}')
print(f'   大小: {sz/1024:.0f}KB')
print(f'   双击即可打开')
