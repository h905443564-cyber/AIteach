# -*- coding: utf-8 -*-
"""
培训材料网页 · 1280×720 分辨率铁律校验器

用途：校验任意一份培训材料 HTML 演示稿是否严格满足「画布固定 1280×720」：
  1. 画布（.deck）渲染尺寸必须恰为 1280×720（scale=1 时为 1:1；其它窗口仅整体等比缩放）；
  2. 每一页（.slide）内的非装饰元素都必须落在 1280×720 画布内，不得溢出；
  3. 页内正文不得与底部导航（.nav）重叠。

用法：
  python 工具/check_1280x720.py 演示稿/内蒙版_演示稿.html
依赖：本机 Chrome / Edge（headless），仅用标准库。

实现说明：
  - 通过注入量测脚本 + Chrome --dump-dom 取回 JSON 结果；
  - Chrome headless=new 在 Windows 下 --window-size 的视口比窗口小（宽 -16、高 -95），
    故用 1296×815 窗口得到精确 1280×720 视口，并在脚本内再校验 innerWidth/innerHeight。
"""
import json
import os
import re
import subprocess
import sys
import tempfile

CANVAS_W, CANVAS_H = 1280, 720
WIN_W, WIN_H = CANVAS_W + 16, CANVAS_H + 95  # headless=new Windows：窗口 → 视口 修正量

CHROME_CANDIDATES = [
    r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
]

AUDIT_JS = r'''
<script>
window.addEventListener('load', function () {
  setTimeout(function () {
    var deck = document.getElementById('deck');
    if (!deck) { document.body.innerHTML = '<pre id="audit">@@AUDIT@@{"error":"no .deck"}@@END@@</pre>'; return; }
    var dr = deck.getBoundingClientRect();
    var scale = dr.width / 1280;
    var navEl = document.getElementById('nav');
    var nav = navEl ? navEl.getBoundingClientRect() : null;
    var nr = nav ? { l: (nav.left - dr.left) / scale, t: (nav.top - dr.top) / scale,
                     r: (nav.right - dr.left) / scale, b: (nav.bottom - dr.top) / scale } : null;
    var slides = document.querySelectorAll('.slide');
    slides.forEach(function (s) { s.style.opacity = '1'; s.style.transform = 'none'; s.style.pointerEvents = 'none'; });
    document.body.offsetHeight;
    var skip = '.blob,.bgfill,.divider-bg,.closing-bg,.nav,.lb,style,script';
    var res = {
      viewport: { w: window.innerWidth, h: window.innerHeight },
      canvas: { w: Math.round(dr.width / scale), h: Math.round(dr.height / scale), cssW: dr.width, cssH: dr.height, scale: scale },
      nav: nr, slides: []
    };
    slides.forEach(function (s) {
      var idx = Number(s.getAttribute('data-index'));
      var over = [], navHit = [];
      s.querySelectorAll('*').forEach(function (el) {
        if (el.closest(skip)) return;
        if (el.classList && el.classList.contains('slide')) return;
        var r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return;
        var l = (r.left - dr.left) / scale, t = (r.top - dr.top) / scale;
        var rr = (r.right - dr.left) / scale, b = (r.bottom - dr.top) / scale;
        var txt = (el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 34);
        if (b > 720.5 || rr > 1280.5 || l < -0.5 || t < -0.5) {
          over.push({ tag: el.tagName, cls: (el.getAttribute('class') || '').slice(0, 40),
                      l: Math.round(l), t: Math.round(t), r: Math.round(rr), b: Math.round(b), txt: txt });
        }
        if (nr && b > nr.t + 2 && rr > nr.l + 2 && t < nr.b && l < nr.r && el.children.length === 0 && txt) {
          navHit.push({ txt: txt, l: Math.round(l), t: Math.round(t), r: Math.round(rr), b: Math.round(b) });
        }
      });
      res.slides.push({ idx: idx, over: over.slice(0, 8), overCount: over.length, navHit: navHit.slice(0, 6) });
    });
    res.slides.sort(function (a, b) { return a.idx - b.idx; });
    document.body.innerHTML = '<pre id="audit">@@AUDIT@@' + JSON.stringify(res) + '@@END@@</pre>';
  }, 800);
});
</script>
'''


def find_browser():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    raise SystemExit('未找到 Chrome / Edge，无法执行渲染校验')


def static_checks(html):
    issues = []
    if not re.search(r'<meta[^>]+name=["\']viewport["\'][^>]+width=1280', html):
        issues.append('缺少 <meta name="viewport" content="width=1280,height=720">')
    m = re.search(r'\.deck\s*\{[^}]*width:\s*1280px\s*;[^}]*height:\s*720px', html, re.S)
    if not m:
        issues.append('.deck 画布未声明为固定 1280px×720px')
    if re.search(r'\.deck\s*\{[^}]*width:\s*\d+vw', html, re.S):
        issues.append('.deck 使用了 vw 自适应宽度，违背 1280×720 铁律')
    return issues


def main():
    if len(sys.argv) < 2:
        raise SystemExit('用法：python check_1280x720.py <演示稿.html>')
    path = os.path.abspath(sys.argv[1])
    html = open(path, encoding='utf-8').read()
    issues = static_checks(html)

    tmpdir = tempfile.mkdtemp(prefix='check1280_')
    audit = os.path.join(tmpdir, 'audit.html')
    open(audit, 'w', encoding='utf-8').write(html.replace('</body>', AUDIT_JS + '</body>', 1))

    browser = find_browser()
    url = 'file:///' + audit.replace('\\', '/')
    proc = subprocess.run(
        [browser, '--headless=new', '--disable-gpu', '--hide-scrollbars',
         '--window-size=%d,%d' % (WIN_W, WIN_H), '--virtual-time-budget=9000',
         '--dump-dom', url],
        capture_output=True, timeout=120)
    out = proc.stdout.decode('utf-8', errors='replace')
    m = re.search(r'@@AUDIT@@(.*?)@@END@@', out, re.S)
    if not m:
        raise SystemExit('量测脚本未返回结果（页面可能过大或 Chrome 无头失败）')
    raw = (m.group(1).replace('&lt;', '<').replace('&gt;', '>')
           .replace('&quot;', '"').replace('&amp;', '&'))
    data = json.loads(raw)
    if 'error' in data:
        raise SystemExit('量测失败：' + data['error'])

    vp, cv = data['viewport'], data['canvas']
    print('文件：%s' % path)
    print('视口：%d×%d ｜ 画布：%d×%d（CSS %g×%g，scale=%g）' % (
        vp['w'], vp['h'], cv['w'], cv['h'], cv['cssW'], cv['cssH'], cv['scale']))
    if vp['w'] != CANVAS_W or vp['h'] != CANVAS_H:
        issues.append('渲染视口不是 1280×720（实际 %d×%d），缩放后量测基准失真' % (vp['w'], vp['h']))
    if cv['w'] != CANVAS_W or cv['h'] != CANVAS_H:
        issues.append('画布尺寸不是 1280×720（实际 %d×%d）' % (cv['w'], cv['h']))

    bad_pages = 0
    for sl in data['slides']:
        if sl['overCount'] or sl['navHit']:
            bad_pages += 1
            print('✗ P%-2d 溢出 %d 处%s' % (sl['idx'] + 1, sl['overCount'],
                                          '，压导航 %d 处' % len(sl['navHit']) if sl['navHit'] else ''))
            for o in sl['over']:
                print('    溢出 %s.%s 边界(左%d 上%d 右%d 下%d) 「%s」' % (
                    o['tag'], o['cls'] or '-', o['l'], o['t'], o['r'], o['b'], o['txt']))
            for n in sl['navHit']:
                print('    压导航 边界(左%d 上%d 右%d 下%d) 「%s」' % (n['l'], n['t'], n['r'], n['b'], n['txt']))
    total = len(data['slides'])
    if bad_pages:
        issues.append('%d / %d 页存在溢出或压导航' % (bad_pages, total))
    if not issues:
        print('✓ 通过：%d 页全部落在 1280×720 画布内，无溢出、无压导航' % total)
        return 0
    print('\n未通过：')
    for i in issues:
        print('  - ' + i)
    return 1


if __name__ == '__main__':
    sys.exit(main())
