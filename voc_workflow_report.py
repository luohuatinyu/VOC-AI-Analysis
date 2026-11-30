"""Render a category-independent VOC report using the shared five-page layout."""
from urllib.parse import quote, urlsplit

from voc_decision_report import esc, plain_table, write_report_pages


EXPERIENCE = {"好评", "爽点", "痛点", "后果", "应对"}
NOTE = "提及率的分母为该商品的全部有效评价。同一条评价可提到多个主题，占比不相加。"
FILES = (
    ("逐条评价与原文", "evidence.html"),
    ("采集记录", "collection-coverage.json"),
    ("筛查明细", "prepared.jsonl"),
    ("逐条证据", "observations.jsonl"),
    ("主题归并", "themes.jsonl"),
    ("发布自审", "audit.json"),
    ("盲审抽样原文", "audit-sample.jsonl"),
    ("报告数据及指标明细", "report-data.json"),
    ("分页结构", "report-pages.json"),
)


def paragraph(text):
    return f"<p>{esc(text)}</p>"


def display(value):
    if value is None or value == "":
        return "待补"
    if isinstance(value, dict):
        return " · ".join(f"{key} {display(item)}" for key, item in value.items()) or "待补"
    if isinstance(value, list):
        return " · ".join(display(item) for item in value) or "待补"
    return str(value)


def evidence_url(key):
    return "evidence.html#" + quote(str(key), safe="")


def insight_cards(insights):
    if not insights:
        return paragraph("还没有通过证据校验的关键洞见。采集进度和缺口见数据口径页。")
    cards = []
    for insight in insights:
        refs = "".join(
            f'<li><a href="{esc(evidence_url(key))}">评价 {esc(key)} · 查看原文</a></li>'
            for key in insight["review_keys"]
        )
        cards.append(f'<article class="panel"><h3>{esc(insight["title"])}</h3>'
                     f'{paragraph(display(insight["evidence"]))}'
                     f'<p><strong>产品指引</strong> {esc(display(insight["action"]))}</p>'
                     f'<ul class="ref-list">{refs}</ul></article>')
    return '<div class="decisions">' + "".join(cards) + "</div>"


def metric_matrix(items, coverage, empty):
    if not items:
        return paragraph(empty)
    lookup = {(m["product"], m["kind"], m["topic"]): m for m in items}
    products = [row["product"] for row in coverage]
    strengths = {}
    for m in items:
        label = (m["kind"], m["topic"])
        strengths[label] = max(strengths.get(label, 0), m["percent"] or 0)
    labels = sorted(strengths, key=lambda k: (k[0], -strengths[k], k[1]))
    heads = ["<th scope='col'>主题</th>"] + [
        f'<th scope="col">{esc(row["product"])}<br><small>有效评价 {row["accept"]:,}</small></th>'
        for row in coverage
    ]
    lines = []
    for kind, topic in labels:
        cells = [f'<th scope="row">{esc(topic)}<br><small>{esc(kind)}</small></th>']
        for product in products:
            m = lookup.get((product, kind, topic))
            if not m or not m["denominator"]:
                cells.append("<td>—</td>")
                continue
            percent = 100 * m["numerator"] / m["denominator"]
            number = f"{percent:.1f}%"
            keys = m.get("review_keys", [])
            value = (f'<a class="pct" aria-label="{esc(topic)} {number}，查看原文例证" '
                     f'href="{esc(evidence_url(keys[0]))}">{number}</a>'
                     if keys else f'<span class="pct">{number}</span>')
            cells.append(f'<td class="measure">{value}<small>{m["numerator"]:,}/{m["denominator"]:,}</small>'
                         f'<div class="bar" aria-hidden="true"><span style="width:{percent:.2f}%"></span></div></td>')
        lines.append("<tr>" + "".join(cells) + "</tr>")
    return (f'<p>{esc(NOTE)}</p><div class="table-frame"><table class="metric"><thead><tr>'
            + "".join(heads) + "</tr></thead><tbody>" + "".join(lines) + "</tbody></table></div>"
            + '<p class="note">“—”表示待补。点击有链接的百分比可打开原文例证，全部命中评价编号保存在报告数据中。</p>')


def market_cards(rows):
    if not rows:
        return paragraph("商品价格及配置待补。")
    cards = []
    for row in rows:
        url = row.get("url") or ""
        parsed = urlsplit(url)
        link = (f'<p><a href="{esc(url)}">查看商品页</a></p>'
                if parsed.scheme == "https" and parsed.hostname else "")
        date = row.get("captured_at", "")[:10]
        cards.append(f'<article class="panel"><h3>{esc(row["product"])}</h3>'
                     f'{paragraph(display(row["status"]))}{paragraph(display(row["details"]))}'
                     f'{paragraph(f"采集日期 {date}") if date else ""}{link}</article>')
    return "".join(cards)


def method_page(out, data):
    coverage = data["coverage"]
    table = plain_table(
        ["商品", "整理输入", "纳入", "排除", "待复核"],
        [[row[k] for k in ("product", "input", "accept", "exclude", "review")] for row in coverage],
    ) if coverage else paragraph("本轮未取得评价供整理。")
    variant_rows = []
    for row in coverage:
        if row.get("accept"):
            label, count = next(iter(row.get("variants", {}).items()), ("未知", 0))
            total = row["accept"]
            variant_rows.append([row["product"], label, f"{count/total:.1%}（{count}/{total}）" if count else "未知",
                                 row.get("without_variant", total)])
    variants = ('<h3>评价规格构成</h3>' + plain_table(
        ["商品", "最集中的已知规格", "占全部纳入评价", "规格未知条数"], variant_rows,
    )) if variant_rows else ""
    limits = "".join(f"<li>{esc(display(note))}</li>" for note in data["limitations"])
    source_pages = data.get("source_pages") or []
    page_table = ""
    if source_pages:
        if isinstance(source_pages, dict):
            page_table = '<h3>采集覆盖</h3>' + paragraph(display(source_pages))
        elif all(isinstance(row, dict) for row in source_pages):
            page_table = '<h3>采集覆盖</h3>' + plain_table(
                ["商品", "取得页数", "原文条数", "停止原因"],
                [[display(row.get(k)) for k in ("product", "pages", "reviews", "stop")]
                 for row in source_pages],
            )
    links = "".join(f'<li><a href="{filename}">{label}</a></li>' for label, filename in FILES
                    if filename == "report-pages.json" or (out / filename).is_file())
    return (f'<section id="method"><h2>数据口径与证据</h2>{paragraph(NOTE)}{table}{variants}{page_table}'
            f'<h3>使用范围</h3><ul>{limits}</ul><h3>过程数据</h3><ul>{links}</ul></section>')


def render(out, data):
    """Write the five report pages and layout index for a validated workflow result."""
    out.mkdir(parents=True, exist_ok=True)
    experiences = [m for m in data["metrics"] if m["kind"] in EXPERIENCE]
    audiences = [m for m in data["metrics"] if m["kind"] not in EXPERIENCE]
    content = {
        "insights": '<section id="insights"><h2>VOC 关键洞见</h2>'
                    + insight_cards(data["insights"]) + "</section>",
        "experience": '<section id="experience"><h2>产品体验</h2>'
                      + metric_matrix(experiences, data["coverage"], "当前没有可统计的体验证据。") + "</section>",
        "audience": '<section id="audience"><h2>人群与场景</h2>'
                    + metric_matrix(audiences, data["coverage"], "当前没有经核对的人群、场景或选购证据。") + "</section>",
        "market": '<section id="market"><h2>价格与产品定义</h2>'
                  + market_cards(data["market"]) + "</section>",
        "method": method_page(out, data),
    }
    write_report_pages(out, data["title"], data["lead"], content)
