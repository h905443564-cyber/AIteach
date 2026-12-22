# -*- coding: utf-8 -*-
"""
内蒙版演示稿 v3b 重构脚本（27 页 → 21 页）

输入：归档/v20261221b_演示稿27页/内蒙版_演示稿.html（27 页，v20261221b 口径修正版）
输出：演示稿/内蒙版_演示稿.html（21 页）

v3 结构：PART01 重排（六个共性问题 → 智多星是什么 → 数字人 IP：发仔）；PART02 核心能力
        （知识库 / 业务能力 / 多 Agent 智能助手）；四能力概括并入「智多星是什么」；
        PART03 六场景；PART04 接入与共创（合并页）。
v3b 修订：① 加回「本次交流概览」；② 重做「智多星是什么」（去杂，保留三条主线）；
        ③ 重做「接入与共创」（减字）；④ 分隔页去掉 chips；⑤ 画布严格锁定 1280×720（.deck overflow:hidden），仅整体等比缩放。
"""
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '归档', 'v20261221b_演示稿27页', '内蒙版_演示稿.html')
OUT = os.path.join(ROOT, '演示稿', '内蒙版_演示稿.html')

s = io.open(SRC, encoding='utf-8').read()
deck_end = s.index('</div><!-- /deck -->')
idx = [m.start() for m in re.finditer(r'<!-- ═+ P\d+ ', s)]
prefix = s[:idx[0]]
suffix = s[deck_end:]
blocks = []
for i, st in enumerate(idx):
    en = idx[i + 1] if i + 1 < len(idx) else deck_end
    blocks.append(s[st:en].rstrip() + '\n')
assert len(blocks) == 27, len(blocks)

# ⑤ 画布边界画布内装饰不再外溢：.slide 保持 overflow:visible，页边界由 .deck 统一裁切
_a = 'transition:opacity .45s ease,transform .45s ease;\n  overflow:hidden;\n}'
_b = 'transition:opacity .45s ease,transform .45s ease;\n  overflow:visible;\n}'
assert _a in prefix, 'slide css not found'
prefix = prefix.replace(_a, _b)

# ⑥ 分辨率铁律（2026-12-21 用户明确）：画布严格固定 1280×720，只允许整体等比缩放，内部排版不随视口变化
_a_deck = ('.deck{position:absolute;left:50%;top:50%;z-index:1;width:1280px;height:720px;\n'
           '  transform:translate(-50%,-50%) scale(var(--deck-scale,1));transform-origin:center center}')
_b_deck = ('/* 分辨率铁律：画布严格固定 1280×720（培训材料网页统一标准），仅整体等比缩放；装饰不溢出画布 */\n'
           '.deck{position:absolute;left:50%;top:50%;z-index:1;width:1280px;height:720px;overflow:hidden;\n'
           '  transform:translate(-50%,-50%) scale(var(--deck-scale,1));transform-origin:center center}')
assert _a_deck in prefix, 'deck css not found'
prefix = prefix.replace(_a_deck, _b_deck)


def rep(text, pairs, label):
    for a, b in pairs:
        assert a in text, '[%s] 未找到：%s' % (label, a[:50])
        text = text.replace(a, b)
    return text


# ---------- 0. 本次交流概览（原 P2 加回，文案按四段新结构改写）----------
p_overview = blocks[1]
p_overview = rep(p_overview, [
    ('<p>通联的 AI 底座是什么 · 为什么要有它 · 由「发仔」把能力送到你面前</p>',
     '<p>为什么做 · 它是什么 · 由「发仔」把能力送到你面前</p>'),
    ('<div><h3>智多星的能力</h3><p>技术架构 · 能力全景 · 知识库 · 业务调用 · 文件生成 · 平台管理</p></div>',
     '<div><h3>智多星的核心能力</h3><p>知识库 · 业务能力 · 多 Agent 智能助手</p></div>'),
    ('<div><h3>已发布的服务</h3><p>智能助手 · 八个业务场景</p></div>',
     '<div><h3>已发布的服务</h3><p>六个已验证的业务场景</p></div>'),
    ('<div><h3>接入与共创</h3><p>四种接入方式 · 共创支持 · 能力边界 · 改进方向</p></div>',
     '<div><h3>接入与共创</h3><p>四种接入方式 · 三条共创路径 · 能力边界 · 改进方向</p></div>'),
], 'P2 概览')
# 行内样式里按 data-index=1 控制 agenda 撑满，加回后 index 正好仍为 1

# ---------- 1. 分隔页（去掉 chips，只留标题 + 一句副标题）----------
_chips_re = re.compile(r'\s*<div class="divider-chips">.*?</div>\s*(?=</div>\s*</div>\s*<!--|</div>\s*</div>\s*$)', re.S)


def strip_chips(text, label):
    m = re.search(r'\n\s*<div class="divider-chips">.*?\n\s*</div>\n', text, re.S)
    assert m, '[%s] chips 未找到' % label
    return text[:m.start()] + '\n' + text[m.end():]


d1 = rep(blocks[2], [('由谁把能力送到你面前，以及底座是什么', '为什么做 · 它是什么 · 再由「发仔」把能力送到你面前')], 'D1')
d1 = strip_chips(d1, 'D1')

d2 = rep(blocks[6], [
    ('>智多星的能力</h2>', '>智多星的核心能力</h2>'),
    ('全栈自研架构 · 四项能力 —— 知识 / 业务调用 / 文件生成 / 平台管理',
     '知识库 · 业务能力 · 多 Agent 智能助手 —— 答得准、查得到、办得了的底气'),
], 'D2')
d2 = strip_chips(d2, 'D2')

d3 = rep(blocks[13], [
    ('已上线的智能助手 · 已验证的业务场景 · 可复用的共创能力',
     '六个已验证的业务场景 —— 全部基于现有能力与已收录知识，不是规划中的功能<br><span style="font-size:18px;color:rgba(255,255,255,.55)">知识问答 · 日常统计 · 资料变更 · 接入联调 · 文件生成 · 对外服务</span>'),
], 'D3')
d3 = strip_chips(d3, 'D3')

d4 = rep(blocks[22], [
    ('四种接入方式 · 已开放的能力 · 能做的边界 · 改进的方向 —— 欢迎一起参与',
     '四种接入方式 · 三条共创路径 · 能做的边界 · 改进的方向 —— 欢迎一起参与'),
], 'D4')
d4 = strip_chips(d4, 'D4')

# ---------- 2. 六个共性问题（原 P6，内容不动；卡片内容垂直居中，避免卡片拉高后底部空）----------
# 受众适配（2026-12-21）：各版本面向不同人群，不沿用「老问题」这类带受众预设的旧称，改为中性「共性问题 / 问题 NN」
p_why = blocks[5]
p_why = p_why.replace('flex-direction:column;gap:6px', 'flex-direction:column;justify-content:center;gap:7px')
p_why = p_why.replace('六个老问题', '六个共性问题').replace('>老问题 0', '>问题 0')
assert '老问题' not in p_why, 'p_why 仍含「老问题」'

# ---------- 3. 「智多星是什么」重做：定位一句话 + 三张支撑卡 ----------
p_what = u'''<!-- ════════ P4 智多星是什么（idx 3）════════ -->
<div class="slide" data-index="3">
  <div class="blob blob-blue" style="width:330px;height:330px;bottom:-90px;left:-70px"></div>
  <div class="blob blob-orange" style="width:230px;height:230px;top:-60px;right:8%"></div>
  <div class="content">
    <div class="sec-title">智多星是什么</div>
    <div class="sec-sub">通联支付的统一 AI（人工智能，Artificial Intelligence）基础平台 —— 把大模型、知识库、业务调用、编排、记忆做成一套公共底座</div>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:18px;flex:1;min-height:0">
      <div class="sc-box" style="padding:24px 22px;justify-content:center;gap:12px;border-top:4px solid var(--brand)">
        <div style="width:52px;height:52px;border-radius:13px;background:var(--brand-xl);display:grid;place-items:center;font-size:28px">&#x1f3d7;&#xfe0f;</div>
        <div style="font-size:27px;font-weight:800;color:var(--brand);line-height:1.3">做基建的</div>
        <div style="font-size:15.5px;font-weight:600;color:var(--mut);line-height:1.5">合理的技术架构 · 全可控开发</div>
        <div style="height:1px;background:var(--border);margin:4px 0"></div>
        <div style="display:flex;flex-direction:column;gap:12px;font-size:16.5px;color:var(--ink2);line-height:1.7">
          <div>四层自研架构：入口层 → 智能助手层 → 平台管理层 → AI 内核层</div>
          <div>自建独立算力、只部署开源模型，数据在可控环境内流转</div>
          <div>平台统一管理权限与密钥；业务线不用重复造轮子，按规范「挂」上来就能用</div>
        </div>
      </div>
      <div class="sc-box" style="padding:24px 22px;justify-content:center;gap:12px;border-top:4px solid var(--green)">
        <div style="width:52px;height:52px;border-radius:13px;background:var(--green-l);display:grid;place-items:center;font-size:28px">&#x1f4da;</div>
        <div style="font-size:27px;font-weight:800;color:var(--green);line-height:1.3">懂业务的</div>
        <div style="font-size:15.5px;font-weight:600;color:var(--mut);line-height:1.5">深度的自建知识库</div>
        <div style="height:1px;background:var(--border);margin:4px 0"></div>
        <div style="display:flex;flex-direction:column;gap:12px;font-size:16.5px;color:var(--ink2);line-height:1.7">
          <div>公共 / 部门 / 个人三级知识库，覆盖 12 个业务域</div>
          <div>公共知识库 87 篇：收银宝 23 · 云商通 17 · 跨境 13 · 收付通 10</div>
          <div>按仅内部 / 仅外部 / 全部控制可见范围，回答带引用溯源</div>
        </div>
      </div>
      <div class="sc-box" style="padding:24px 22px;justify-content:center;gap:12px;border-top:4px solid var(--accent)">
        <div style="width:52px;height:52px;border-radius:13px;background:var(--accent-l);display:grid;place-items:center;font-size:28px">&#x26a1;</div>
        <div style="font-size:27px;font-weight:800;color:var(--accent);line-height:1.3">能办事的</div>
        <div style="font-size:15.5px;font-weight:600;color:var(--mut);line-height:1.5">具备业务系统能力与文件生成</div>
        <div style="height:1px;background:var(--border);margin:4px 0"></div>
        <div style="display:flex;flex-direction:column;gap:12px;font-size:16.5px;color:var(--ink2);line-height:1.7">
          <div>已接入 56 项业务能力、6 大业务域，对外 21 项</div>
          <div>一句话查商户、查交易、查结算；终端新增报备可直接发起办理</div>
          <div>生成 Word / Excel / PPT（演示文稿，PowerPoint）/ 图表；安全沙箱里跑程序算结果</div>
        </div>
      </div>
    </div>
    <div style="margin-top:14px;padding:10px 18px;border-radius:var(--radius);background:linear-gradient(135deg,var(--brand-xl),#E8F4FD);border:1px solid rgba(0,91,172,.12)">
      <div style="font-size:16px;color:var(--ink);line-height:1.6"><strong>&#x1f517; 那用户看到的是谁？</strong>底座在背后，送到你面前的是「发仔」—— 下一页认识这个数字人。</div>
    </div>
  </div>
</div>
'''

# ---------- 4. 数字人 IP：发仔（原 P4 改写）----------
p_fz = blocks[3]
p_fz = rep(p_fz, [
    ('<div class="sec-title">发仔是谁</div>', '<div class="sec-title">数字人 IP：发仔</div>'),
    ('<div class="sec-sub">发仔是门面，智多星是底座，智多星的能力是通过发仔送到你面前。</div>',
     '<div class="sec-sub">怎么一眼认出是通联的 AI 服务 —— 认准这个数字人：发仔</div>'),
    ('&#x1f464; 为什么要有发仔',
     '&#x1f464; 为什么是「一个人」，而不是一个系统'),
    ('发仔 —— 通联的<strong>数字人服务形象</strong>。只需要记住：<strong>有问题，找发仔</strong>。',
     'AI 看不见、摸不着 —— 发仔就是通联的<strong>数字人 IP（知识产权形象，Intellectual Property）</strong>：见到发仔，就是通联的 AI 服务。<strong>有问题，找发仔</strong>。'),
    ('&#x2699;&#xfe0f; 发仔和智多星的关系',
     '&#x2699;&#xfe0f; 发仔和智多星：门面与底座'),
    ('<strong>智多星</strong> —— 通联统一的 AI 底座，为发仔提供知识与数据能力。',
     '<strong>智多星</strong>在背后提供知识、业务能力与文件生成 —— 前面讲的每一项，都经由<strong>发仔</strong>送到你面前。'),
], 'P4')

# ---------- 5. 知识库、业务调用（原 P10 / P11，不动）----------
p_kb = blocks[9]
p_api = blocks[10]

# ---------- 6. 多 Agent 智能助手（原 P15 改写）----------
FOOT = 'margin-top:auto;padding-top:7px;border-top:1px dashed var(--border);font-size:12.5px;color:var(--mut);line-height:1.5'
p_agent = blocks[14]
p_agent = rep(p_agent, [
    ('<div class="sec-title">智能助手</div>', '<div class="sec-title">多 Agent 智能助手</div>'),
    ('<div class="sec-sub">不同场景，不同人设 —— 平台里住着几位「助手」，各管一摊</div>',
     '''<div class="sec-sub" style="margin-bottom:14px">不是一个大模型在答，而是一组 Agent 各管一摊 —— 用户看到的都是「发仔」</div>
    <div style="margin-bottom:12px;padding:9px 15px;border-radius:10px;background:var(--card);border:1px solid var(--border);box-shadow:var(--shadow);font-size:14.5px;color:var(--ink2);line-height:1.55"><strong style="color:var(--brand)">多 Agent 怎么分工：</strong>同一套底座、同一份知识、同一套业务能力，按「服务谁、干什么」拆成四个 Agent —— 对内提效、对外服务、客服接待，外加一个平台自用的对话助手。</div>'''),
    ('>知识问答<br>内部业务查询<br>联调排障<br>公网搜索<br>平台运行分析</div>',
     '>知识问答<br>内部业务查询<br>联调排障<br>公网搜索<br>平台运行分析</div>\n        <div style="%s">常见：查资料 · 查内部数据 · 联调排障</div>' % FOOT),
    ('<br>公网搜索<br><span style="color:var(--mut);font-size:13.5px">只查自己名下的数据</span></div>',
     '<br>公网搜索<br><span style="color:var(--mut);font-size:13.5px">只查自己名下的数据</span></div>\n        <div style="%s">常见：「我这个月结算了多少？」</div>' % FOOT),
    ('<br>必要时转人工<br><span style="color:var(--mut);font-size:13.5px">能办就办、办不了转人</span></div>',
     '<br>必要时转人工<br><span style="color:var(--mut);font-size:13.5px">能办就办、办不了转人</span></div>\n        <div style="%s">常见：「帮我查一下昨天那笔交易」</div>' % FOOT),
    ('自动生成会话标题<br>自动生成会话摘要<br><span style="color:var(--mut);font-size:13.5px">平台自用 · 辅助会话管理</span></div>',
     '自动生成会话标题<br>自动生成会话摘要<br><span style="color:var(--mut);font-size:13.5px">平台自用 · 辅助会话管理</span></div>\n        <div style="%s">平台自用，业务用户不直接接触</div>' % FOOT),
    ('&#x1f517;</span> 同一套底座，能同时撑起「内部提效」和「外部服务」两条线，不用为每个场景各建一套。\n    </div>',
     '''&#x1f517;</span> 同一套底座、一份知识、一套接口，四个助手共用 —— 能同时撑起「内部提效」和「外部服务」两条线，不用每个场景各建一套。
    </div>
    <div class="tip" style="margin-top:9px;padding:9px 14px;font-size:14.5px;align-items:center">
      <span style="font-size:16px;margin-right:3px">&#x1f6e1;&#xfe0f;</span> <strong>共享底座、不越界：</strong>四个助手共用同一份知识、同一套业务能力与权限边界；对外与客服的助手只查自己名下的数据。
    </div>'''),
], 'P15')

# ---------- 7. 六个场景（原 P17–P22，不动）----------
scenes = blocks[16:22]
# 场景页左上角序号徽标按 6 个场景重排为 01–06（归档页里是 01/02/03/06/07/08，跳号）
for _i, _sc in enumerate(scenes):
    _sc2, _n = re.subn(r'(flex-shrink:0">)\d\d(</span>)', lambda m: m.group(1) + '%02d' % (_i + 1) + m.group(2), _sc, count=1)
    assert _n == 1, '场景序号徽标未替换 idx=%d' % _i
    scenes[_i] = _sc2
# P17 对外服务卡片的「痛点」标签改中性「现状」（受众适配，避免把受众经验预设成痛点）
assert '>痛点</span>' in scenes[5]
scenes[5] = scenes[5].replace('>痛点</span>', '>现状</span>')

# ---------- 8. 「接入与共创」重做：减字，两区 + 一行底条 ----------
p_access = u'''<!-- ════════ P18 接入与共创（idx 17）════════ -->
<div class="slide" data-index="17">
  <div class="blob blob-blue" style="width:300px;height:300px;bottom:-90px;right:-60px;opacity:.12"></div>
  <div class="blob blob-orange" style="width:240px;height:240px;top:-70px;left:-40px"></div>
  <div class="content">
    <div class="sec-title">接入与共创</div>
    <div class="sec-sub">四条路把 AI 接进你的系统，三条路径把你手上的东西变成平台能力</div>
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:9px">
      <span class="mchip mchip-blue" style="font-size:15px;padding:4px 14px">接入 · 四种方式</span>
      <span style="font-size:14px;color:var(--mut)">不需要懂 AI 底层，按自己的情况选一种</span>
    </div>
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;flex:1.15;min-height:0">
      <div style="padding:16px 17px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--brand);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:8px"><span style="font-size:20px">&#x1f50c;</span><span style="font-size:12.5px;font-weight:700;color:var(--mut)">方式 01</span><span class="mchip mchip-blue" style="margin-left:auto;font-size:12px;padding:2px 9px">有接口</span></div>
        <div style="font-size:20px;font-weight:700;color:var(--brand);line-height:1.3">业务能力挂接</div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">把已有的业务接口挂上来，AI 就能查你的业务数据（账户、交易等）</div>
      </div>
      <div style="padding:16px 17px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--green);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:8px"><span style="font-size:20px">&#x1f5bc;&#xfe0f;</span><span style="font-size:12.5px;font-weight:700;color:var(--mut)">方式 02</span><span class="mchip mchip-green" style="margin-left:auto;font-size:12px;padding:2px 9px">有页面</span></div>
        <div style="font-size:20px;font-weight:700;color:var(--green);line-height:1.3">页面嵌入</div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">在现有系统里嵌一个链接，就多一个 AI 对话窗口</div>
      </div>
      <div style="padding:16px 17px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--accent);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:8px"><span style="font-size:20px">&#x1f310;</span><span style="font-size:12.5px;font-weight:700;color:var(--mut)">方式 03</span><span class="mchip mchip-orange" style="margin-left:auto;font-size:12px;padding:2px 9px">有前端</span></div>
        <div style="font-size:20px;font-weight:700;color:var(--accent);line-height:1.3">开放接口调用</div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">有自己的前端，按标准协议调用 AI 能力，用应用密钥鉴权</div>
      </div>
      <div style="padding:16px 17px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--purple);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:8px"><span style="font-size:20px">&#x1f504;</span><span style="font-size:12.5px;font-weight:700;color:var(--mut)">方式 04</span><span class="mchip mchip-purple" style="margin-left:auto;font-size:12px;padding:2px 9px">已有应用</span></div>
        <div style="font-size:20px;font-weight:700;color:var(--purple);line-height:1.3">对接已有 AI 应用</div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">已用第三方 AI 应用，按约定协议接入，统一计量</div>
      </div>
    </div>
    <div style="display:flex;align-items:center;gap:10px;margin:14px 0 9px">
      <span class="mchip mchip-green" style="font-size:15px;padding:4px 14px">共创 · 三条路径</span>
      <span style="font-size:14px;color:var(--mut)">有想法 / 有经验 / 有系统 —— 把你们手上的东西变成平台能复用的能力</span>
    </div>
    <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px;flex:1;min-height:0">
      <div style="padding:16px 18px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--brand);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:9px"><span style="font-size:20px">&#x1f916;</span><span style="font-size:19px;font-weight:700;color:var(--brand)">Agent · 智能体</span><span class="mchip mchip-blue" style="margin-left:auto;font-size:12px;padding:2px 9px">有想法 → 建 Agent</span></div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">想要一个贴合自己业务的智能体 —— 现成方向直接用，也能基于框架搭一个。</div>
        <div style="font-size:13px;color:var(--mut);line-height:1.5">已备好：装配框架、开发规范、示例智能体</div>
      </div>
      <div style="padding:16px 18px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--green);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:9px"><span style="font-size:20px">&#x1f9e9;</span><span style="font-size:19px;font-weight:700;color:var(--green)">Skills · 技能包</span><span class="mchip mchip-green" style="margin-left:auto;font-size:12px;padding:2px 9px">有经验 → 沉淀 Skill</span></div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">有一套工作流或经验 —— 抽象成技能包，一次沉淀、长期复用。</div>
        <div style="font-size:13px;color:var(--mut);line-height:1.5">已备好：技能包模板、沉淀规范、示例参考</div>
      </div>
      <div style="padding:16px 18px;border-radius:var(--radius);background:var(--card);border:1px solid var(--border);border-top:4px solid var(--accent);box-shadow:var(--shadow);display:flex;flex-direction:column;justify-content:center;gap:9px">
        <div style="display:flex;align-items:center;gap:9px"><span style="font-size:20px">&#x1f310;</span><span style="font-size:19px;font-weight:700;color:var(--accent)">MCP · 开放接入</span><span class="mchip mchip-orange" style="margin-left:auto;font-size:12px;padding:2px 9px">有系统 → MCP 接入</span></div>
        <div style="font-size:14.5px;color:var(--ink2);line-height:1.65">有一套系统 —— 按标准 MCP（模型上下文协议，Model Context Protocol）协议接入，直接调用知识库与服务。</div>
        <div style="font-size:13px;color:var(--mut);line-height:1.5">已备好：接入规范、联调支持、示例服务</div>
      </div>
    </div>
    <div class="tip" style="margin-top:12px;padding:10px 16px;font-size:14.5px;display:block">
      <span style="font-size:16px;margin-right:4px">&#x1f381;</span><strong style="color:var(--brand-d)">接入后得到：</strong>一个能查、能办、能答的 AI 助手，平台统一的知识库、权限、密钥与内外隔离；<strong style="color:var(--brand-d)">AI Coding 支持：</strong>可打包 SDK（软件开发工具包，Software Development Kit）给发仔学习，生成符合通联规范的接入代码。
    </div>
  </div>
</div>
'''

# ---------- 9. 边界与方向、结束页（不动）----------
p_border = blocks[25]
# 场景总数与「已发布的服务」口径对齐：六个已验证场景
assert '8 个业务场景已就位' in p_border
p_border = p_border.replace('8 个业务场景已就位', '6 个业务场景已就位')
p_closing = blocks[26]

new_blocks = [
    (blocks[0], '封面'),
    (p_overview, '本次交流概览'),
    (d1, '分隔页 PART 01 · 智多星介绍'),
    (p_why, '为什么做智多星 · 六个共性问题'),
    (p_what, '智多星是什么'),
    (p_fz, '数字人 IP：发仔'),
    (d2, '分隔页 PART 02 · 智多星的核心能力'),
    (p_kb, '知识库'),
    (p_api, '业务调用能力'),
    (p_agent, '多 Agent 智能助手'),
    (d3, '分隔页 PART 03 · 已发布的服务'),
    (scenes[0], '场景 01 知识问答与培训赋能'),
    (scenes[1], '场景 02 日常商户统计'),
    (scenes[2], '场景 03 商户资料变更'),
    (scenes[3], '场景 04 接入联调报错'),
    (scenes[4], '场景 05 文件生成与数据处理'),
    (scenes[5], '场景 06 对外服务：商户自助与智能客服'),
    (d4, '分隔页 PART 04 · 接入与共创'),
    (p_access, '接入与共创'),
    (p_border, '边界与方向'),
    (p_closing, '欢迎交流'),
]

out_parts = []
for i, (blk, title) in enumerate(new_blocks, 1):
    blk = re.sub(r'^<!-- ═+ P\d+[^\n]*-->\n', '', blk)
    blk = re.sub(r'^(\s*)<div class="slide" data-index="\d+">', r'\1<div class="slide" data-index="%d">' % (i - 1), blk, count=1, flags=re.M)
    # 概览页的行内样式也要指向新 index
    blk = blk.replace('<style>.slide[data-index="1"] .agenda-item{flex:1}</style>',
                      '<style>.slide[data-index="%d"] .agenda-item{flex:1}</style>' % (i - 1))
    header = '<!-- ════════ P%d %s（idx %d）════════ -->\n' % (i, title, i - 1)
    out_parts.append(header + blk.strip() + '\n')

html = prefix + '\n\n'.join(out_parts) + '\n\n' + suffix
assert html.count('class="slide"') == 21, html.count('class="slide"')
io.open(OUT, 'w', encoding='utf-8').write(html)
print('written', OUT, len(html), 'slides', html.count('class="slide"'))
