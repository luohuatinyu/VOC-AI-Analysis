"""Create a decision-first VOC report from the existing local evidence."""
import hashlib
import html
import json
from collections import Counter, defaultdict
from pathlib import Path

from voc_report import CSS
from voc_taobao_analysis import write_json
from voc_taobao_publish import read_rows

MODELS = (
    ("DJI Osmo Pocket 3", "Pocket 3"),
    ("DJI Osmo Pocket 4", "Pocket 4"),
    ("Insta360 Luna Ultra", "Luna Ultra"),
)
POSITIVE = {"好评", "爽点"}
BASE = [
    ("画质与色彩获好评", "成像与色彩", POSITIVE),
    ("便携与握持获好评", "便携与握持", POSITIVE),
    ("走拍稳定获好评", "走拍稳定与防抖", POSITIVE),
    ("上手与开拍获好评", "上手与开拍", POSITIVE),
]
TRADEOFFS = [
    ("屏幕与构图获好评", "屏幕与构图", POSITIVE),
    ("长焦与变焦获好评", "长焦与变焦", POSITIVE),
    ("发热或烫手获负向提及", "热感与发热", {"痛点"}),
    ("提到另购或准备存储卡", "开拍前需额外准备存储", {"痛点"}),
]
SCENARIOS = [
    ("实际旅行与外出记录", "旅行与外出记录", {"场景"}),
    ("实际 Vlog 与内容制作", "Vlog 与内容制作", {"场景"}),
    ("实际演唱会与舞台", "演唱会与舞台", {"场景"}),
    ("明确提及亲子与家庭记录", "亲子与家庭记录", {"场景"}),
]
EXTRA = [
    ("实际手机连接中断", "手机连接中断", {"痛点"}),
]
REPORT_PAGES = (
    ("insights", "report.html", "VOC 关键洞见", "证据支持的发现及产品指引"),
    ("experience", "experience.html", "产品体验", "基本功、好评点、痛点及差异化信号"),
    ("audience", "audience.html", "人群与场景", "有原话支撑的使用任务和目标人群"),
    ("market", "market.html", "价格与产品定义", "竞品配置、价格锚点和产品取舍"),
    ("method", "method.html", "数据口径与证据", "分母、样本边界、复核和过程数据"),
)
EXTRA_CSS = """
header{padding:42px 0 25px}
.hero{max-width:940px;margin:15px 0;color:#e8f4ef;font-size:18px}
.frame{max-width:1100px}
.main-decision{font-size:19px;line-height:1.65}
.decisions{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));gap:14px}
.decisions .panel{margin:0;align-self:stretch}
.decision-type{font-weight:650;color:#216253;margin-bottom:7px}
table.metric th:first-child{width:24%}
table.metric th{min-width:150px}
table.metric td:first-child{font-weight:600}
.pct{font-size:19px;font-weight:650;text-decoration:none}
.measure small{display:inline-block;margin-left:6px;color:#536760;white-space:nowrap}
.bar{height:7px;background:#e8efe9;border-radius:9px;margin-top:5px}
.bar span{display:block;height:100%;border-radius:9px;background:#32745e}
.risk .bar span{background:#a7612d}
.note{font-size:14px;color:#526863;margin-top:9px}
.more{padding:10px 14px}
details{background:white;border:1px solid #cedcd6;border-radius:12px;margin-bottom:14px;padding:13px}
summary{cursor:pointer;font-weight:600}
.metric-source{scroll-margin-top:15px}
.metric-source ul{margin-top:12px}
.metric-source li{overflow-wrap:anywhere}
nav a[aria-current=page]{border-bottom:2px solid #b4e7d3;font-weight:700;text-decoration:none}
.pagination-nav{display:flex;align-items:center;justify-content:space-between;gap:12px;
  margin:24px 0 6px;padding-top:14px;border-top:1px solid #cedcd6}
.pagination-nav a{color:#154f42}
.page-position{color:#526863;font-size:14px}
@media print{.bar span{print-color-adjust:exact}.decisions{display:block}.decisions .panel{margin-bottom:10px}}
"""


def esc(text):
    return html.escape(str(text), quote=True)


def write_page(path, title, lead, nav, body, active=None):
    links = []
    for label, url in nav:
        current = ' aria-current="page"' if url == active else ""
        links.append(f'<a href="{esc(url)}"{current}>{esc(label)}</a>')
    links.append('<a href="https://github.com/luohuatinyu/VOC-AI-Analysis">返回 GitHub 项目</a>')
    path.write_text(f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><style>{CSS}{EXTRA_CSS}</style></head>
<body><header><div class="frame"><h1>{esc(title)}</h1><p class="hero">{esc(lead)}</p><nav aria-label="报告目录">{"".join(links)}</nav></div></header>
<main><div class="frame">{body}</div></main></body></html>''', encoding="utf-8")


def write_report_pages(out, title, lead, content):
    nav = [(label, filename) for _, filename, label, _ in REPORT_PAGES]
    page_layout = []
    for i, (key, filename, label, purpose) in enumerate(REPORT_PAGES):
        previous = (f'<a rel="prev" href="{esc(nav[i-1][1])}">上一页 · {esc(nav[i-1][0])}</a>'
                    if i > 0 else "<span></span>")
        next_page = (f'<a rel="next" href="{esc(nav[i+1][1])}">下一页 · {esc(nav[i+1][0])}</a>'
                     if i+1 < len(nav) else "<span></span>")
        footer = (f'<nav class="pagination-nav" aria-label="翻页">{previous}'
                  f'<span class="page-position">{i+1} / {len(nav)}</span>{next_page}</nav>')
        write_page(out/filename, title, lead, nav, content[key]+footer, active=filename)
        page_layout.append(dict(id=key, order=i+1, title=label, purpose=purpose, file=filename))
    write_json(out/"report-pages.json", dict(schema_version=1, pages=page_layout))


def plain_table(headers, rows):
    heads = "".join(f"<th scope='col'>{esc(h)}</th>" for h in headers)
    values = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f'<div class="table-frame"><table><thead><tr>{heads}</tr></thead><tbody>{values}</tbody></table></div>'


def main():
    root = Path("runs")
    process = root / "taobao-voc-report-2026-11-30"
    category = root / "pocket-gimbal-category-voc-2026-11-30"
    out = root / "pocket-gimbal-decision-voc-2026-11-30"
    out.mkdir(parents=True, exist_ok=True)
    rows = read_rows(process / "prepared.jsonl")
    evidence = read_rows(process / "observations.jsonl")
    market = json.loads((category / "market.json").read_text())
    review_source = json.loads((category / "self-review.json").read_text())
    by_key = {r["review_key"]: r for r in rows}
    by_id = {(r["product"], str(r["id"])): r for r in rows}
    cohorts = {p: {r["review_key"] for r in rows if r["product"] == p and r["decision"] == "accept"}
               for p, _ in MODELS}
    counts = {p: len(ids) for p, ids in cohorts.items()}
    observed = defaultdict(set)
    for o in evidence:
        r = by_key[o["review_key"]]
        assert o["quote"] == r["text"][slice(*o["span"])] and r["review_key"] in cohorts[r["product"]]
        observed[r["product"], o["kind"], o["topic"]].add(r["review_key"])
    all_metrics = []
    metrics_by_label = {}
    for i, (label, topic, kinds) in enumerate(BASE + TRADEOFFS + SCENARIOS + EXTRA, 1):
        metrics_by_label[label] = {}
        for mi, (product, short) in enumerate(MODELS, 1):
            ids = set().union(*(observed[product, kind, topic] for kind in kinds))
            assert ids <= cohorts[product]
            metric = dict(id=f"m{i}-{mi}", label=label, product=product, short=short, topic=topic,
                          kinds=sorted(kinds), numerator=len(ids), denominator=counts[product],
                          percent=round(100 * len(ids) / counts[product], 1), review_keys=sorted(ids))
            all_metrics.append(metric)
            metrics_by_label[label][short] = metric

    def amount(metric):
        return f"{metric['percent']:.1f}%（{metric['numerator']:,}/{metric['denominator']:,}）"

    def metric_link(label, model):
        m = metrics_by_label[label][model]
        return f'<a href="evidence.html#{m["id"]}">{amount(m)}</a>'

    def excerpt(mid, identifier, quote):
        product = dict((s,p) for p,s in MODELS)[mid]
        r = by_id[product, identifier]
        assert r["decision"] == "accept" and quote in r["text"], (mid, identifier, quote)
        return (f'<li>「{esc(quote)}」<br><a href="../pocket-gimbal-category-voc-2026-11-30/evidence.html'
                f'#{esc(r["review_key"])}">{esc(mid)} · 查看原文</a></li>')

    luna_screen = metrics_by_label["屏幕与构图获好评"]["Luna Ultra"]
    luna_screen_top = Counter(by_key[k]["sku"] for k in luna_screen["review_keys"]).most_common(1)[0][1]

    def metrics_table(items, risk=False):
        tag = "metric risk" if risk else "metric"
        heads = "<th scope='col'>主题</th>" + "".join(f"<th scope='col'>{s}<br><small>有效评价 {counts[p]:,}</small></th>" for p,s in MODELS)
        data = []
        for name, _, _ in items:
            line = f"<tr><th scope='row'>{esc(name)}</th>"
            for _, short in MODELS:
                m = metrics_by_label[name][short]
                line += (f'<td class="measure"><a class="pct" href="evidence.html#{m["id"]}">'
                         f'{m["percent"]:.1f}%</a><small>{m["numerator"]:,}/{m["denominator"]:,}</small>'
                         f'<div class="bar" aria-hidden="true"><span style="width:{m["percent"]}%"></span></div></td>')
            data.append(line + "</tr>")
        return f'<div class="table-frame"><table class="{tag}"><thead><tr>{heads}</tr></thead><tbody>{"".join(data)}</tbody></table></div>'

    insights = [
        dict(focus="品类基本功", title="三款评价共同指向画质、便携和走拍稳定",
             body=f'三款评价里，成像与色彩正向提及率都在 {metric_link("画质与色彩获好评","Luna Ultra")} 到 {metric_link("画质与色彩获好评","Pocket 3")} 之间。便携和走拍稳定在三个型号都反复出现。',
             action="标准版优先验证轻量、走动防抖和直出。将单手快拍纳入旅行与带娃任务的实测，记录从取机到首段可用素材的时间，以及单手任务完成率。",
             quotes=[("Pocket 3","1282340908175","随时抓拍娃的瞬间，单手就能拍"),
                     ("Pocket 3","1318275142353","防抖拉满，不用后期大幅度防抖")]),
        dict(focus="使用风险", title="拍摄或连接中断会影响素材交付",
             body=f'Pocket 3 发热或烫手的负向提及为 {metric_link("发热或烫手获负向提及","Pocket 3")}。另有云台限位导致中断和 Pocket 4 App 反复断联个案。严重后果值得优先复测，出现的频率在现有数据里无法估计。',
             action="分开验收首次开拍、连续录制、文件保全和手机导出。用同条件的 30 分钟与 60 分钟录制检查警告、停录、文件可读性和导出成功率。",
             quotes=[("Pocket 3","1307899624572","外出拍摄时云台频繁弹出限位提示，直接中断拍摄"),
                     ("Pocket 4","1317736532045","两分钟就要断联重新连接一次")]),
        dict(focus="进阶机会", title="长焦和分离屏在特定任务里有价值",
             body=f'Luna Ultra 的屏幕与构图正向提及是 {metric_link("屏幕与构图获好评","Luna Ultra")}，其中 {luna_screen_top} 条来自同一商品。长焦与变焦是 {metric_link("长焦与变焦获好评","Luna Ultra")}。两项统计都包含相关基础体验。可拆屏的具体价值来自远机位构图的原话。',
             action="分别对演唱会用户和单人创作者测试长焦与远程监看。用共同任务和套装总价验证愿付溢价，再决定保留哪项能力。",
             quotes=[("Luna Ultra","1317662066657","解决了出门拍照需要反复和拍摄者确认取景问题"),
                     ("Luna Ultra","1317285338614","主摄切长焦会闪断")]),
    ]
    cards = "".join(
        f'<article class="panel"><div class="decision-type">{esc(d["focus"])}</div><h3>{esc(d["title"])}</h3>'
        f'<p>{d["body"]}</p><p><strong>产品指引</strong> {esc(d["action"])}</p><ul class="ref-list">'
        + "".join(excerpt(*q) for q in d["quotes"]) + "</ul></article>" for d in insights
    )
    prices = [[r["product"], r["size"], f'¥{r["price"]:,}'] for r in market["prices"]]
    coverage_rows = []
    for product, nickname in MODELS:
        scope = cohorts[product]
        sku_count = Counter(str(by_key[key]["sku"]) for key in scope).most_common(1)[0][1]
        scene_keys = set().union(*(keys for (p, k, _), keys in observed.items() if p == product and k == "场景"))
        profile_keys = set().union(*(keys for (p, k, _), keys in observed.items() if p == product and k == "人群线索"))
        coverage_rows.append([nickname, f"{len(scope):,}",
                              f"{len(scene_keys)/len(scope):.1%}（{len(scene_keys):,}/{len(scope):,}）",
                              f"{len(profile_keys)/len(scope):.1%}（{len(profile_keys):,}/{len(scope):,}）",
                              f"{sku_count/len(scope):.1%}（{sku_count:,}/{len(scope):,}）"])
    denominator_note = "提及率为提及该主题的独立评价数 ÷ 该型号全部有效评价数。各页沿用同一分母。同一评价可提及多个主题，比例不相加。条形统一采用 0–100% 刻度。"
    pages = {
        "insights": f'''
<section id="insights"><h2>VOC 关键洞见</h2>
<p class="main-decision"><strong>标准版优先验证画质、便携与走拍稳定。</strong> 旅行与家庭作为首轮测试场景。素材交付单独验收，长焦与分离屏进入进阶验证。</p>
<div class="decisions">{cards}</div></section>''',
        "experience": f'''
<section id="experience"><h2>产品体验</h2><p>{esc(denominator_note)}</p>
<h3>基本功 · 正向提及率</h3>{metrics_table(BASE)}
<p class="note">同一主题跨三款都有提及，适合选为品类基本功。Pocket 4 样本较少，比例适合定位主题，不用于判定机型高低。</p>
<h3>取舍 · 差异化好评与使用摩擦</h3>{metrics_table(TRADEOFFS, True)}
<p class="note">屏幕与构图包括机身屏等体验。百分比只代表当前样本被识别的提及，尤其不能作为发生故障的概率。</p>
</section>''',
        "audience": f'''
<section id="audience"><h2>人群与场景</h2>
<p>建议把旅行与家庭记录者作为首轮待验证人群。单人创作者和舞台拍摄者作为进阶需求的验证人群。</p>
<h3>有明确原话的实际场景</h3>{metrics_table(SCENARIOS)}
<p class="note">场景比例仍按同一分母计算。大量评价只谈产品属性，未说明场景。旅行和家庭是建议先验证的客群，不能用这些比例估计人群市场规模。</p>
</section>''',
        "market": f'''
<section id="market"><h2>价格与产品定义</h2>
<p>官网样本中，两款标准套装标价为 ¥2,399–3,199。进阶方案用 ¥3,999 及相邻套装做愿付价格测试。按完成任务所需的机身、存储、麦克风和供电成本做对照。</p>
{plain_table(["机型","配置","官网显示快照"], prices)}
<p class="note">五个代表性配置，采集日期 {esc(market['as_checked'])}。Pocket 4 和 Luna Ultra 有内置存储，另购卡的评价包含扩容动机。价格口径和官方来源见<a href="../pocket-gimbal-category-voc-2026-11-30/report.html#sources">品类报告出处</a>。</p>
<h3>配置差异</h3>
{plain_table(["机型","画质与焦段","云台与便携","存储与工作流","出处"], market["specs"])}
</section>''',
        "method": f'''
<section id="method"><h2>数据口径与证据</h2>
<p>{esc(denominator_note)}</p>
{plain_table(["机型","固定分母（条）","明确场景","画像线索","最大商品链接占比"], coverage_rows)}
<p class="note">来源是淘宝和天猫已纳入的 {sum(counts.values()):,} 条评价。三个机型的输入评级均为 good，样本集中于少数商品。日本乐天和论坛用于核对主题及反例，未纳入报告分母。比例保留一位小数。</p>
<h3>完整过程</h3>
<ul><li><a href="evidence.html">逐项数据与全部命中评价</a></li>
<li><a href="self-review.json">本版发布前自审</a></li>
<li><a href="report-pages.json">可复用的报告页结构</a></li>
<li><a href="../pocket-gimbal-category-voc-2026-11-30/report.html#process">采集、筛查、统计与跨来源过程</a></li></ul>
</section>''',
    }

    drill = ['<p>每行均可回到完整原文及筛查记录。按前端同一口径显示分子、分母和百分比。</p>']
    for m in all_metrics:
        links = "".join(
            f'<li><a href="../pocket-gimbal-category-voc-2026-11-30/evidence.html#{esc(k)}">'
            f'{esc(k)}</a> · 评价 ID {esc(by_key[k]["id"])} · 商品 {esc(by_key[k]["sku"])}</li>'
            for k in m["review_keys"])
        drill.append(
            f'<details id="{m["id"]}" class="metric-source"><summary>{esc(m["short"])} · {esc(m["label"])} · {amount(m)}</summary>'
            + (f"<ul>{links}</ul>" if links else "<p>当前样本未识别该项提及。</p>") + "</details>")
    drill.append('<script>const openTarget=()=>{const n=document.getElementById(location.hash.slice(1));if(n){n.open=true;n.scrollIntoView();}};window.addEventListener("hashchange",openTarget);openTarget();</script>')
    assert sum(counts.values()) == review_source["counts"]["china_accepted"] == 2012
    assert counts == {"DJI Osmo Pocket 3":1589,"DJI Osmo Pocket 4":121,"Insta360 Luna Ultra":302}
    assert all(m["denominator"] == counts[m["product"]] and
               m["numerator"] == len(m["review_keys"]) and
               m["percent"] == round(100*m["numerator"]/m["denominator"],1)
               for m in all_metrics)
    assert len({m["id"] for m in all_metrics}) == len(all_metrics)
    write_json(out / "decision-metrics.json", dict(denominator="各机型全部有效评价", counts=counts, metrics=all_metrics))
    write_json(out / "self-review.json", dict(
        scope="品类产品优先级和概念验证", release_status="conditional", checked_before_report=True,
        checks=[
            "报告各页的评价百分比均按同型号全部有效评价复算。口径贯穿主题、痛点和实际场景。",
            "每个指标的独立评价键、分子和分母经过程序校验。关键洞见各有原话与产品指引。",
            "口碑提及与故障率区别已落到措辞。低频严重风险按后果进入复测。Luna 屏幕主题保留商品集中度限制。",
            "次级渠道和不同分母的敏感性结果保留在原品类证据报告。价格为五个代表套装的官网显示快照。",
        ],
        reviewed_inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in
                         (process/"prepared.jsonl",process/"observations.jsonl",category/"market.json")}))
    write_page(out/"evidence.html", "比例的逐条评价依据", "每款的分母是该款全部有效评价。",
               [("返回 VOC 报告","report.html"),("机器可读指标","decision-metrics.json")], "".join(drill))
    write_report_pages(out, "口袋云台相机 VOC 报告",
                       f"淘系 {sum(counts.values()):,} 条有效评价｜Pocket 3、Pocket 4、Luna Ultra｜2026-11-30",
                       pages)
    print(out.resolve())


if __name__ == "__main__":
    main()
