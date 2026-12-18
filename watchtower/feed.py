"""RSS 订阅源生成器：把 reports/ 下的早报、晚报、周报汇成一份标准 RSS 2.0（feed.xml）。

用法：
  python watchtower/feed.py                # 生成 feed.xml（默认取最新 60 条）
  python watchtower/feed.py --limit 100    # 自定义条数
  python watchtower/feed.py --out feed.xml # 自定义输出路径

订阅地址（仓库 public 后二选一）：
  https://raw.githubusercontent.com/<user>/<repo>/main/feed.xml
  https://cdn.jsdelivr.net/gh/<user>/<repo>@main/feed.xml
"""

import argparse
import html
import re
import sys
from datetime import datetime, timedelta, timezone
from email.utils import formatdate
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from watchtower.utils import REPO_ROOT, repo_report_url  # noqa: E402

CN_TZ = timezone(timedelta(hours=8))
DAILY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(morning|evening)$")
WEEKLY_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-weekly$")
SLOT_TIME = {"morning": (8, 30), "evening": (20, 0), "weekly": (21, 0)}
SLOT_LABEL = {"morning": "早报", "evening": "晚报", "weekly": "周报"}


def collect_reports(reports_dir):
    """扫描 reports/，返回按时间倒序排列的条目列表。"""
    entries = []
    for p in reports_dir.glob("*.md"):
        stem = p.stem
        m = DAILY_RE.match(stem)
        if m:
            date_str, slot = m.group(1), m.group(2)
        else:
            w = WEEKLY_RE.match(stem)
            if not w:
                continue  # 跳过旧命名的 2026-08-19.md 等
            date_str, slot = w.group(1), "weekly"
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            continue
        hh, mm = SLOT_TIME[slot]
        dt = datetime(d.year, d.month, d.day, hh, mm, tzinfo=CN_TZ)
        entries.append({
            "file": p.name,
            "path": p,
            "date": date_str,
            "slot": slot,
            "dt": dt,
        })
    entries.sort(key=lambda e: e["dt"], reverse=True)
    return entries


def extract_body(text, slot):
    """日报取「AI 机会报告」部分，周报取「尾版简讯」之前的部分。"""
    if slot == "weekly":
        m = re.search(r"^(.*?)(?=^##\s*尾版简讯|\Z)", text, re.S | re.M)
        body = m.group(1).strip() if m else text
    else:
        m = re.search(r"^##\s*AI 机会报告\s*\n(.*?)(?=^##\s*附录|\Z)", text, re.S | re.M)
        body = m.group(1).strip() if m else text
    body = "\n".join(l for l in body.splitlines() if not l.strip().startswith("> ⚠️"))
    return body.strip() or text.strip()


def _inline(s):
    """行内格式：**粗体**、[文字](链接)。输入已做 HTML 转义。"""
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    return s


def md_to_html(md):
    """轻量 Markdown → HTML（标题/表格/列表/粗体/链接/段落），够 RSS 阅读器渲染。"""
    lines = md.splitlines()
    out = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        # 表格
        if line.lstrip().startswith("|"):
            block = []
            while i < n and lines[i].lstrip().startswith("|"):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for b in block:
                cells = [c.strip() for c in b.strip("|").split("|")]
                if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    continue  # 分隔行
                rows.append(cells)
            if rows:
                html_rows = []
                for ri, cells in enumerate(rows):
                    tag = "th" if ri == 0 else "td"
                    html_rows.append(
                        "<tr>" + "".join(f"<{tag}>{_inline(html.escape(c))}</{tag}>" for c in cells) + "</tr>")
                out.append("<table border=\"1\" cellspacing=\"0\" cellpadding=\"4\">" + "".join(html_rows) + "</table>")
            continue
        # 标题
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            lvl = min(len(m.group(1)) + 1, 4)
            out.append(f"<h{lvl}>{_inline(html.escape(m.group(2)))}</h{lvl}>")
            i += 1
            continue
        # 列表
        if re.match(r"^[-•*]\s+", line):
            items = []
            while i < n and re.match(r"^[-•*]\s+", lines[i].strip()):
                items.append(_inline(html.escape(re.sub(r"^[-•*]\s+", "", lines[i].strip()))))
                i += 1
            out.append("<ul>" + "".join(f"<li>{it}</li>" for it in items) + "</ul>")
            continue
        # 引用
        if line.lstrip().startswith(">"):
            quote = []
            while i < n and lines[i].lstrip().startswith(">"):
                quote.append(html.escape(lines[i].strip().lstrip(">").strip()))
                i += 1
            out.append("<blockquote><p>" + "<br>".join(quote) + "</p></blockquote>")
            continue
        # 段落
        para = [html.escape(line.strip())]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|[-•*]\s|>|\|)", lines[i].strip()):
            para.append(html.escape(lines[i].strip()))
            i += 1
        out.append("<p>" + _inline(" ".join(para)) + "</p>")
    return "\n".join(out)


def build_feed(entries, limit=60, self_url=""):
    items = []
    for e in entries[:limit]:
        text = e["path"].read_text(encoding="utf-8")
        # 标题取第一行 "# 瞭望塔早报 · 2026-12-18"
        first = text.splitlines()[0].lstrip("# ").strip() if text else e["file"]
        title = first or f"瞭望塔{SLOT_LABEL[e['slot']]} · {e['date']}"
        link = repo_report_url(e["date"], slot=e["slot"])
        body = extract_body(text, e["slot"])
        body_html = md_to_html(body)
        pub = formatdate(e["dt"].timestamp(), usegmt=True)
        items.append({
            "title": title,
            "link": link,
            "guid": link or f"watchtower:{e['date']}-{e['slot']}",
            "pubDate": pub,
            "description": body_html,
        })

    now = formatdate(datetime.now(timezone.utc).timestamp(), usegmt=True)
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        "  <title>瞭望塔 · 每日热点与社会观察</title>",
        "  <link>https://github.com/m9p2t696q5-sys/watchtower</link>",
        "  <description>每天早晚自动扫描全网热榜，AI 从热点中提炼社会观察与机会信号，周日附一周速览。</description>",
        "  <language>zh-CN</language>",
        f"  <lastBuildDate>{now}</lastBuildDate>",
    ]
    if self_url:
        parts.append(f'  <atom:link href="{escape(self_url)}" rel="self" type="application/rss+xml"/>')
    for it in items:
        desc = it["description"].replace("]]>", "]]&gt;")
        parts += [
            "  <item>",
            f"    <title>{escape(it['title'])}</title>",
            f"    <link>{escape(it['link'])}</link>",
            f"    <guid isPermaLink=\"false\">{escape(it['guid'])}</guid>",
            f"    <pubDate>{it['pubDate']}</pubDate>",
            f"    <description><![CDATA[{desc}]]></description>",
            "  </item>",
        ]
    parts += ["</channel>", "</rss>", ""]
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description="生成瞭望塔 RSS 订阅源")
    parser.add_argument("--limit", type=int, default=60, help="保留最新多少条")
    parser.add_argument("--out", default=None, help="输出路径（默认仓库根目录 feed.xml）")
    args = parser.parse_args()

    entries = collect_reports(REPO_ROOT / "reports")
    if not entries:
        print("[feed] 没有找到报告文件", file=sys.stderr)
        sys.exit(1)
    out_path = Path(args.out) if args.out else REPO_ROOT / "feed.xml"
    out_path.write_text(build_feed(entries, limit=args.limit), encoding="utf-8")
    print(f"[feed] 已生成 {out_path}（{min(len(entries), args.limit)} 条，共 {len(entries)} 份报告）")


if __name__ == "__main__":
    main()
