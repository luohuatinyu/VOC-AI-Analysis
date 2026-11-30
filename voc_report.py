"""Render an offline, printable VOC report from prepared statistics and evidence."""

from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit


CSS = """
:root{color-scheme:light;--ink:#172b27;--muted:#526863;--rule:#cedcd6;
  --forest:#154f42;--soft:#eef5f0;--paper:#fff;--amber:#b97523}
*{box-sizing:border-box}
body{margin:0;background:#f4f7f4;color:var(--ink);
  font:15px/1.7 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
a{color:var(--forest);text-underline-offset:.18em}
a:focus-visible{outline:2px solid var(--forest);outline-offset:3px}
.frame{max-width:1180px;margin:0 auto;padding:0 40px}
header{background:#143d34;color:#fff;padding:62px 0 26px}
header h1{max-width:940px;margin:0;font-size:clamp(30px,5vw,50px);line-height:1.25;font-weight:680}
header p{max-width:880px;margin:16px 0 22px;color:#d1e7dd}
nav{display:flex;flex-wrap:wrap;gap:8px 23px;font-size:14px}
nav a{color:#e5f5ec}
main{padding:30px 0 48px}
section{margin:0 0 36px;scroll-margin-top:20px}
h2{font-size:25px;line-height:1.3;margin:0 0 16px}
h3{font-size:17px;line-height:1.45;margin:0 0 12px}
p{margin:0 0 13px}
ul{margin:0;padding-left:1.3em}
li+li{margin-top:6px}
.panel{background:var(--paper);border:1px solid var(--rule);border-radius:14px;padding:22px}
.panel+.panel{margin-top:12px}
.notes{margin-top:18px;background:#fff8ed;border-color:#e8d6bc}
.notes h3{color:#72471c}
.bands{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,175px),1fr));gap:12px;margin-bottom:18px}
.bands h3{margin-bottom:5px}
.count{font-size:27px;font-weight:650;font-variant-numeric:tabular-nums}
.count small,.meta{font-size:13px;font-weight:400;color:var(--muted)}
.track{display:flex;height:7px;overflow:hidden;border-radius:9px;background:#e7eeea;margin:8px 0 5px}
.track span:nth-child(1){background:#29715c}
.track span:nth-child(2){background:#9daea6}
.track span:nth-child(3){background:var(--amber)}
.table-frame{overflow:auto;border:1px solid var(--rule);border-radius:12px;background:#fff}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th,td{padding:11px 13px;text-align:left;vertical-align:top;border-bottom:1px solid #e3ede7}
th{background:var(--soft);font-weight:630;white-space:nowrap}
tbody tr:last-child td{border-bottom:0}
tbody tr:nth-child(even){background:#fafcfb}
.detail+.detail{margin-top:18px}
.detail h3{margin-bottom:8px}
.ref-list{display:grid;gap:8px;padding:0;list-style:none;margin-top:13px}
.ref-list li{background:var(--soft);border-left:3px solid #6b9987;padding:8px 11px;margin:0;overflow-wrap:anywhere}
.ref-list .meta{display:block;margin-top:3px}
.test{padding-top:9px;border-top:1px solid var(--rule);color:var(--forest)}
.test strong{margin-right:10px}
.files{display:flex;flex-wrap:wrap;gap:8px 22px;list-style:none;padding:0}
.files li{margin:0}
@media(max-width:670px){.frame{padding:0 18px}header{padding-top:35px}main{padding-top:22px}
  .panel{padding:15px}th,td{padding:8px 10px}}
@media print{body{background:#fff;font-size:10pt}header{padding:10px 0;background:#fff;color:var(--ink)}
  header p{color:var(--muted);margin-bottom:0}.frame{max-width:none;padding:0}nav{display:none}
  .panel,.detail h3{break-inside:avoid}h2,h3{break-after:avoid}thead{display:table-header-group}
  .table-frame{overflow:visible}th,td{padding:5px 6px}section{margin-bottom:20px}}
"""

PRODUCT_COLUMNS = (
    ("name", "机型"), ("fetched", "已采集"), ("input", "供复筛"),
    ("accept", "纳入"), ("exclude", "排除"), ("review", "待复核"),
    ("experience", "体验"), ("purchase", "选购"),
    ("unknown_scene", "场景未知"), ("unknown_profile", "画像线索未知"),
)


def _text(value):
    return escape("—" if value is None else f"{value:,}" if type(value) is int else str(value))


def _table(columns, rows):
    headers = "".join(f'<th scope="col">{_text(c)}</th>' for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{_text(v)}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="table-frame"><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>'


def _evidence(entries):
    if not entries:
        return ""
    refs = []
    for item in entries:
        key = quote(str(item["key"]), safe="")
        source = " · ".join(_text(item[name]) for name in ("product", "sku") if item.get(name))
        refs.append(f'<li>「{_text(item["quote"])}」<span class="meta">{source} '
                    f'<a href="evidence.html#{key}">查看原文</a></span></li>')
    return '<ul class="ref-list">' + "".join(refs) + "</ul>"


def _coverage(products, limitations):
    cards = []
    for p in products:
        total = p["input"]
        bands = "".join(f'<span style="width:{p[k] / total:.3%}"></span>'
                        for k in ("accept", "exclude", "review")) if total else ""
        cards.append(f'<article class="panel"><h3>{_text(p["name"])}</h3>'
                     f'<div class="count">{_text(p["accept"])} <small>条纳入</small></div>'
                     f'<div class="track" aria-hidden="true">{bands}</div>'
                     f'<div class="meta">排除 {_text(p["exclude"])} · 待复核 {_text(p["review"])}</div></article>')
    rows = [[p[k] for k, _ in PRODUCT_COLUMNS] for p in products]
    table = _table([label for _, label in PRODUCT_COLUMNS], rows)
    notes = "".join(f"<li>{_text(note)}</li>" for note in limitations)
    note_panel = f'<div class="panel notes"><h3>解读边界</h3><ul>{notes}</ul></div>' if notes else ""
    return f'<section id="coverage"><h2>样本与筛查</h2><div class="bands">{"".join(cards)}</div>{table}{note_panel}</section>'


def _findings(items):
    return "".join(f'<article class="panel"><h3>{_text(item["title"])}</h3>'
                   f'<p>{_text(item["body"])}</p>{_evidence(item.get("evidence", []))}</article>'
                   for item in items)


def _details(sections):
    return "".join(f'<article class="detail"><h3>{_text(s["title"])}</h3>'
                   f'{_table(s["columns"], s["rows"])}</article>' for s in sections)


def _hypotheses(items):
    return "".join(f'<article class="panel"><h3>{_text(item["title"])}</h3>'
                   f'<p>{_text(item["body"])}</p><p class="test"><strong>如何验证</strong>'
                   f'{_text(item["test"])}</p>{_evidence(item.get("evidence", []))}</article>'
                   for item in items)


def _artifacts(items):
    links = []
    for item in items:
        path = str(item["path"])
        parsed = urlsplit(path)
        if parsed.scheme or parsed.netloc or "\\" in path:
            raise ValueError(f"Expected a local artifact path: {path!r}")
        links.append(f'<li><a href="{escape(quote(path, safe="/#%"))}">{_text(item["label"])}</a></li>')
    return '<ul class="files">' + "".join(links) + "</ul>"


def _sources(items):
    links = []
    for item in items:
        url = item["url"]
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname:
            raise ValueError("Expected an HTTPS source")
        links.append(f'<li><a href="{escape(url, quote=True)}">{_text(item["label"])}</a></li>')
    return "<ul>" + "".join(links) + "</ul>"


def render_report(data, out_path):
    """Write a UTF-8 report. Evidence links target the adjacent evidence.html file."""
    title = _text(data["title"])
    subtitle = _text(data["subtitle"])
    sections = [("coverage", "样本与筛查", _coverage(data["products"], data["limitations"]))]
    content_blocks = [
        ("findings", "主要发现", "highlights", _findings),
        ("detail", "分组统计", "sections", _details),
        ("hypotheses", "产品定义假设", "hypotheses", _hypotheses),
        ("sources", "市场资料与论坛出处", "sources", _sources),
        ("process", "过程数据", "artifacts", _artifacts),
    ]
    if data.get("definition_first"):
        content_blocks[1], content_blocks[2] = content_blocks[2], content_blocks[1]
    for anchor, label, key, render in content_blocks:
        if data.get(key):
            sections.append((anchor, label, f'<section id="{anchor}"><h2>{label}</h2>{render(data[key])}</section>'))
    nav = "".join(f'<a href="#{anchor}">{label}</a>' for anchor, label, _ in sections)
    content = "".join(html for _, _, html in sections)
    document = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>{CSS}</style>
</head>
<body>
<header><div class="frame"><h1>{title}</h1><p>{subtitle}</p><nav aria-label="报告目录">{nav}</nav></div></header>
<main class="frame">{content}</main>
</body>
</html>
"""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(document, encoding="utf-8")
