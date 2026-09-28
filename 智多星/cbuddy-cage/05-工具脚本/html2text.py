#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
html2text.py —— 离线 HTML 文档页 → 干净 Markdown 文本（用于题库抽取的阶段 1「清洗与解构」）

适用场景：
  - mrdoc / 语雀 / Confluence 等文档中心的「另存为 HTML」页面
  - 正文被 JS 以 base64 内嵌（如 mrdoc 的 `var b64 = '...'`）的页面
  - 扫描件导出的 HTML（配合 --max-preview 抽查）

仅依赖 Python 标准库。

用法：
  python html2text.py <input.html> -o <output.md>          # 转换
  python html2text.py <input.html> --outline               # 只打印标题树与每章字数
  python html2text.py <input.html> -o out.md --min-chars 2 # 丢弃过短的标题
"""
import argparse
import base64
import html
import re
import sys
from html.parser import HTMLParser

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------- 内容抽取
def extract_inner(html_text):
    """若正文被 base64 内嵌则解码；否则原样返回。"""
    m = re.search(r"var\s+b64\s*=\s*'([A-Za-z0-9+/=\s]{200,})'", html_text)
    if m:
        raw = re.sub(r"\s+", "", m.group(1))
        try:
            decoded = base64.b64decode(raw).decode("utf-8", errors="ignore")
            if "<html" in decoded.lower():
                return decoded, "base64"
        except Exception:
            pass
    return html_text, "raw"


# ---------------------------------------------------------------- HTML → Markdown
SKIP = {"script", "style", "noscript", "svg", "head"}
VOID = {"meta", "link", "br", "img", "hr", "input", "source", "area", "base", "col"}
HEAD_LEVEL = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
BLOCK_END = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
             "pre", "blockquote", "table", "section"}


class Html2Md(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out = []            # 输出行
        self.buf = ""            # 行内缓冲
        self.skip_stack = []
        self.in_cell = False
        self.cell_chars = 0
        self.row_cells = []
        self.in_pre = False
        self.in_heading = False

    # ---- 工具
    def _flush_line(self):
        line = self.buf.strip()
        self.buf = ""
        return line

    def _emit(self, text):
        if text:
            self.out.append(text)

    # ---- 标签处理
    @property
    def skipping(self):
        return bool(self.skip_stack)

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if not self.skipping:
                if tag == "img":
                    d = dict(attrs)
                    self._emit("![%s](%s)" % (d.get("alt", "图片"), d.get("src", "")))
                elif tag == "br":
                    self.buf += " "
            return
        if tag in SKIP:
            self.skip_stack.append(tag)
            return
        if self.skipping:
            return
        if self.in_heading:
            # 标题内部的元素不再产生换行/flush，避免标题文本被拆行
            return
        if tag in HEAD_LEVEL:
            line = self._flush_line()
            if line:
                self._emit(line)
            self.in_heading = True
            self.buf = "#" * HEAD_LEVEL[tag] + " "
        elif tag == "li":
            line = self._flush_line()
            if line:
                self._emit(line)
            self.buf = "- "
        elif tag == "table":
            line = self._flush_line()
            if line:
                self._emit(line)
            self._emit("")
        elif tag == "tr":
            self.row_cells = []
            self.cell_chars = 0
            self.in_cell = True
        elif tag in ("td", "th"):
            self.row_cells.append("")
        elif tag == "pre":
            self.in_pre = True
            line = self._flush_line()
            if line:
                self._emit(line)
            self._emit("```")

    def handle_endtag(self, tag):
        if self.skipping:
            if tag in SKIP:
                # 弹出到并包含同名标签，容忍嵌套与非成对标签
                while self.skip_stack:
                    if self.skip_stack.pop() == tag:
                        break
            return
        if tag in HEAD_LEVEL:
            line = self._flush_line()
            if line:
                self._emit(line)
            self.in_heading = False
        elif tag in ("p", "li", "div", "blockquote", "section"):
            line = self._flush_line()
            if line:
                self._emit(line)
        elif tag in ("td", "th"):
            if self.row_cells:
                self.row_cells[-1] = self._flush_line()
        elif tag == "tr":
            if self.row_cells:
                self._emit("| " + " | ".join(c.replace("|", "\\|") for c in self.row_cells) + " |")
                self.row_cells = []
        elif tag == "table":
            self._emit("")
        elif tag == "pre":
            line = self._flush_line()
            if line:
                self._emit(line)
            self._emit("```")
            self._emit("")
            self.in_pre = False

    def handle_data(self, data):
        if self.skipping:
            return
        self.buf += data


def to_markdown(html_text):
    p = Html2Md()
    p.feed(html_text)
    p.close()
    tail = p._flush_line()
    if tail:
        p._emit(tail)

    lines = []
    prev_blank = True
    for ln in p.out:
        ln = ln.replace("\u00a0", " ").rstrip()
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            ln = m.group(1) + " " + re.sub(r"\s+", " ", m.group(2)).strip()
        if not ln.strip():
            if prev_blank:
                continue
            prev_blank = True
        else:
            prev_blank = False
        lines.append(ln)
    text = "\n".join(lines).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


# ---------------------------------------------------------------- 大纲
def outline(md):
    lines = md.splitlines()
    heads = []
    for i, ln in enumerate(lines):
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            heads.append((len(m.group(1)), m.group(2).strip(), i))
    rows = []
    for idx, (lv, title, i) in enumerate(heads):
        end_line = len(lines)
        for lv2, t2, j in heads[idx + 1:]:
            if lv2 <= lv:
                end_line = j
                break
        rows.append((lv, title, sum(len(x) for x in lines[i:end_line])))
    return rows, len(md)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="离线 HTML 文档页 → Markdown（题库抽取阶段 1 清洗）")
    ap.add_argument("input", help="输入 HTML 文件")
    ap.add_argument("-o", "--output", help="输出 Markdown 文件")
    ap.add_argument("--outline", action="store_true", help="只打印标题树与每章字数")
    ap.add_argument("--min-chars", type=int, default=0, help="大纲模式下忽略正文少于 N 字的标题")
    args = ap.parse_args()

    raw = open(args.input, encoding="utf-8", errors="ignore").read()
    html_text, how = extract_inner(raw)
    md = to_markdown(html_text)
    print("来源: %s  ｜ 正文提取方式: %s  ｜ 输出字符数: %d" % (args.input, how, len(md)))

    if args.output:
        open(args.output, "w", encoding="utf-8").write(md)
        print("已写出:", args.output, "（%d 字）" % len(md))

    rows, _ = outline(md)
    if args.outline:
        for lv, title, size in rows:
            if size >= args.min_chars:
                print("  " * (lv - 1) + "#" * lv + " " + title + "   [%d 字]" % size)
        return

    if not (args.output or args.outline):
        print(md[:3000])
    print("标题数: %d" % len(rows))


if __name__ == "__main__":
    main()
