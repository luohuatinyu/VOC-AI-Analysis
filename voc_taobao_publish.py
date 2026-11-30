"""Publish an audited local pocket-camera VOC run and its evidence browser."""
import argparse
import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import voc_camera_rules as rules
from voc_report import render_report
from voc_taobao_analysis import integrity, write_json, write_jsonl


def read_rows(path):
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def evidence_page(path, prepared, observations):
    grouped = defaultdict(list)
    for o in observations:
        grouped[o["review_key"]].append(o)
    esc = html.escape
    parts = ['''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>评价原文与处理记录</title>
<style>
body{max-width:980px;margin:0 auto;padding:30px 20px;background:#f3f7f4;color:#172b27;font:15px/1.7 system-ui}
a{color:#154f42}details{background:#fff;border:1px solid #d4e1da;border-radius:9px;padding:10px 15px;margin:8px 0}
details:target{outline:3px solid #6eab91;scroll-margin:12px}summary{cursor:pointer}small{color:#476159}
blockquote{white-space:pre-wrap;margin:10px 0;background:#edf5ef;padding:12px;overflow-wrap:anywhere}
input,select{font:inherit;padding:5px 8px;margin:3px;border:1px solid #91afa0;border-radius:6px}li{padding:3px}
</style><body><a href="report.html">返回报告</a><h1>评价原文与处理记录</h1>
<label>搜索正文、编号、主题 <input id="search" type="search"></label>
<label>筛查结果 <select id="status"><option value="">全部</option><option value="accept">纳入</option><option value="exclude">排除</option><option value="review">待复核</option></select></label>
<output id="count"></output>''']
    decisions = {"accept": "纳入", "exclude": "排除", "review": "待复核"}
    for r in prepared:
        k = r["review_key"]
        url = r.get("url") or ""
        external = f' · <a href="{esc(url, quote=True)}">商品页</a>' if urlsplit(url).scheme == "https" else ""
        labels = "".join(f"<li>{esc(o['kind'])} · {esc(o['topic'])} · 「{esc(o['quote'])}」</li>"
                         for o in grouped[k])
        parts.append(f'<details id="{esc(k, quote=True)}" data-status="{r["decision"]}">'
                     f'<summary>{esc(k)} · {esc(r["product"])} · {decisions[r["decision"]]} · {esc(r["reason"])}</summary>'
                     f'<small>评价 {esc(str(r.get("id") or ""))} · {esc(r["source"])} · '
                     f'SKU {esc(str(r.get("sku") or ""))} · {esc(str(r.get("date") or ""))} '
                     f'· {esc(str(r.get("variant") or ""))}{external}</small>'
                     f'<blockquote>{esc(r["text"])}</blockquote>{f"<ul>{labels}</ul>" if labels else ""}</details>')
    parts.append('''<script>
const records = [...document.querySelectorAll("details")];
const search = document.querySelector("#search"), status = document.querySelector("#status");
const showCount = document.querySelector("#count");
function filter() {
  const q = search.value.trim().toLowerCase();
  const s = status.value;
  let seen = 0;
  for (const row of records) {
    row.hidden = Boolean((q && !row.textContent.toLowerCase().includes(q)) || (s && row.dataset.status !== s));
    if (!row.hidden) seen++;
  }
  showCount.textContent = "显示 " + seen + " / " + records.length + " 条";
}
function activate() {
  const row = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (row) { search.value = ""; status.value = ""; filter(); row.open = true; row.scrollIntoView(); }
}
search.addEventListener("input", filter);
status.addEventListener("change", filter);
window.addEventListener("hashchange", activate);
filter(); activate();
</script></body></html>''')
    path.write_text("\n".join(parts), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run", type=Path)
    args = ap.parse_args()
    out = args.run
    rows = read_rows(out / "prepared.jsonl")
    obs = read_rows(out / "observations.jsonl")
    themes = read_rows(out / "themes.jsonl")
    checked = integrity(rows, obs, themes)
    summary = json.loads((out / "prepare-summary.json").read_text())
    by_product = defaultdict(list)
    audit_keys = {"pocket3-1344", "pocket3-1454", "pocket3-1119", "pocket3-1025", "pocket3-1478",
                  "pocket3-0331", "pocket3-0923", "pocket3-1886", "pocket3-1989", "pocket3-1666",
                  "pocket3-1579", "pocket3-0829", "pocket3-1112", "pocket3-0726", "pocket3-1189",
                  "pocket4-0127", "pocket4-0144", "pocket4-0083", "pocket4-0133", "pocket4-0090",
                  "pocket4-0068", "pocket4-0064", "pocket4-0149", "pocket4-0154", "pocket4-0134",
                  "pocket4-0130", "pocket4-0078", "pocket4-0151", "pocket4-0027", "pocket4-0010",
                  "luna-ultra-0293", "luna-ultra-0314", "luna-ultra-0246", "luna-ultra-0227",
                  "luna-ultra-0320", "luna-ultra-0079", "luna-ultra-0203", "luna-ultra-0245",
                  "luna-ultra-0271", "luna-ultra-0189", "luna-ultra-0182", "luna-ultra-0219",
                  "luna-ultra-0248", "luna-ultra-0075"}
    manual_ids = set(rules.SUPPLEMENT) | set(rules.HOLD)
    grouped = defaultdict(list)
    for o in obs:
        grouped[o["review_key"]].append(o)
    audit_rows = []
    for r in rows:
        by_product[r["product"]].append(r)
        if r["review_key"] in audit_keys or str(r["id"]) in manual_ids or r["decision"] == "review":
            tags = [kind for kind, condition in (
                ("分层定位抽查", r["review_key"] in audit_keys),
                ("定向案例核对", str(r["id"]) in manual_ids),
                ("待复核集合", r["decision"] == "review"),
            ) if condition]
            audit_rows.append(dict(review_key=r["review_key"], review_id=r["id"], product=r["product"],
                                   sample_type=tags, decision=r["decision"], reason=r["reason"],
                                   observations=[o["observation_id"] for o in grouped[r["review_key"]]]))
    write_jsonl(out / "audit-sample.jsonl", audit_rows)
    audit = dict(release_status="conditional", findings=[
        "逐条校验评价主键、证据所属纳入记录、原文片段位置、主题引用完整性和两层主题结构。",
        "抽查后修正了直播间购物被误归使用场景、故障与担忧混记、简短画质反馈漏提和明显串品等问题。",
        "疑似模板、营销体及无法区分机型的文本留在待复核，报告分母只用已纳入评价。",
        "允许发布该样本内的主题提及和原文个案。输入经历前置关键词筛选，全部平台评级为 good，部分场景、画像及极性可能漏标，未进行用户盲标校准。",
        "各型号与商品入口覆盖不均。样本内比例不可作为平台总体、故障率或机型胜负依据。",
    ], checks=checked, sample_records=len(audit_rows), stratified_checks=len(audit_keys),
                 targeted_case_records=len(manual_ids), rules_version=rules.VERSION)
    write_json(out / "audit.json", audit)

    titles = list(rules.MODEL.values())
    aggregates, panels = {}, []
    sections = []
    sku_table, themes_table, scenes_table, profile_table, deep_table = [], [], [], [], []
    for product, source in zip(titles, summary["inputs"]):
        source_rows = by_product[product]
        accepted = [r for r in source_rows if r["decision"] == "accept"]
        n_exp = sum("experience" in r["evidence_scope"] for r in accepted)
        n_buy = sum("purchase" in r["evidence_scope"] for r in accepted)
        totals = Counter(r["decision"] for r in source_rows)
        topics = defaultdict(set)
        for r in accepted:
            for o in grouped[r["review_key"]]:
                topics[o["kind"], o["topic"]].add(r["review_key"])

        def count(kinds, label):
            return len(set().union(*(topics[kind, label] for kind in kinds)))

        known_scene = set().union(*(ks for (kind, _), ks in topics.items() if kind == "场景"))
        known_profile = set().union(*(ks for (kind, _), ks in topics.items() if kind == "人群线索"))
        panel = dict(name=product, fetched=source["fetched"], input=len(source_rows),
                     accept=totals["accept"], exclude=totals["exclude"], review=totals["review"],
                     experience=n_exp, purchase=n_buy, unknown_scene=totals["accept"]-len(known_scene),
                     unknown_profile=totals["accept"]-len(known_profile))
        panels.append(panel)
        compact = product.replace("DJI Osmo ", "").replace("Insta360 ", "")
        high = sorted({label for kind, label in topics if kind in {"好评", "爽点"}},
                      key=lambda label: (-count(("好评", "爽点"), label), label))
        low = sorted({label for kind, label in topics if kind == "痛点"},
                     key=lambda label: (-count(("痛点",), label), label))
        for label in high[:5]:
            themes_table.append([compact, label, f'{count(("好评","爽点"), label)}/{n_exp}',
                                 f'{count(("痛点",), label)}/{n_exp}'])
        for label in low[:5]:
            deep_table.append([compact, label, f'{count(("痛点",), label)}/{n_exp}'])
        for label in sorted(rules.SCENES.keys() | {"活动与商业轻制作"},
                            key=lambda t: (-count(("场景",),t), -count(("期待",),t),t)):
            counts = (count(("场景",), label), count(("期待",), label))
            if any(counts):
                scenes_table.append([compact, label, f"{counts[0]}/{n_exp}", f"{counts[1]}/{n_buy}"])
        for label in (*rules.PROFILES, "明确自述工作拍摄"):
            value = count(("人群线索",), label)
            if value:
                profile_table.append([compact, label, f'{value}/{totals["accept"]}'])

        groups = {}
        field_sets = {
            "sku": lambda r: str(r["sku"]),
            "source": lambda r: r["source"],
            "month": lambda r: (r["date"] or "未知")[:7],
            "variant": lambda r: r["variant"] or "未知",
        }
        for field, selector in field_sets.items():
            by = defaultdict(list)
            for r in source_rows:
                by[selector(r)].append(r)
            entries = []
            for key, group in sorted(by.items(), key=lambda item: (-len(item[1]),item[0])):
                states = Counter(r["decision"] for r in group)
                local_topics = defaultdict(set)
                for r in group:
                    for o in grouped[r["review_key"]]:
                        local_topics[o["kind"],o["topic"]].add(r["review_key"])
                entries.append(dict(key=key, input=len(group), decisions=dict(states),
                                    topics=[dict(kind=k, topic=t, count=len(ids))
                                            for (k,t),ids in sorted(local_topics.items())]))
                if field == "sku":
                    sku_table.append([compact, key, "、".join(sorted({r["source"] for r in group})),
                                      str(len(group)), str(states["accept"])])
            groups[field] = entries
        aggregates[product] = dict(
            coverage=panel, dates=[min(r["date"] for r in accepted if r.get("date")),
                                   max(r["date"] for r in accepted if r.get("date"))],
            topics=[dict(kind=k, topic=t, count=len(review_keys), review_keys=sorted(review_keys))
                    for (k,t),review_keys in sorted(topics.items())],
            groups=groups,
        )
    write_json(out / "statistics.json", aggregates)

    for title, columns, values in [
        ("体验正向提及最多的主题", ["机型","主题","正向 / 有效体验","负向 / 有效体验"], themes_table),
        ("痛点提及最多的主题", ["机型","主题","评论数 / 有效体验"], deep_table),
        ("实际使用场景与选购期待", ["机型","场景","实际 / 有效体验","明确期待 / 有效选购"], scenes_table),
        ("用户画像线索", ["机型","可定位线索","评论数 / 有效评价"], profile_table),
        ("按商品入口核对覆盖", ["机型","商品 ID","来源字段","复筛输入","纳入"], sku_table),
    ]:
        sections.append(dict(title=title, columns=columns, rows=values))

    by_id = {str(r["id"]):r for r in rows}
    def evidence(*items):
        result = []
        for identifier, quote in items:
            r = by_id[identifier]
            assert r["decision"] == "accept" and quote in r["text"], (identifier,quote)
            result.append(dict(key=r["review_key"], quote=quote, product=r["product"], sku=r["sku"]))
        return result

    def ratio(product_index, kinds, topic):
        p = titles[product_index]
        values = aggregates[p]["topics"]
        keys = set().union(*(set(r["review_keys"]) for r in values if r["kind"] in kinds and r["topic"]==topic))
        return f"{len(keys)}/{panels[product_index]['experience']}"

    p3_walk = ratio(0, ("好评", "爽点"), "走拍稳定与防抖")
    p4_walk = ratio(1, ("好评", "爽点"), "走拍稳定与防抖")
    luna_screen = ratio(2, ("好评", "爽点"), "屏幕与构图")
    findings = [
        dict(title="Pocket 3 · 移动跟拍的价值延伸到单手操作和后期",
             body=f"走拍稳定与防抖获正向提及 {p3_walk}。带娃个案明确描述了腾出一只手抓拍，另一条指出防抖减轻了后期处理。这两个使用收益可作为任务测试的目标。",
             evidence=evidence(("1282340908175","随时抓拍娃的瞬间，单手就能拍"),
                               ("1318275142353","防抖拉满，不用后期大幅度防抖"))),
        dict(title="Pocket 4 · 把现场拍摄和快速交付放在同一条任务里",
             body=f"走拍稳定与防抖获正向提及 {p4_walk}。有用户用它拍活动、快速剪发朋友圈，有家庭记录用户报告约三秒启动。另有 App 反复断联和升级后无法使用的独立个案，需要在交付流程中验证。",
             evidence=evidence(("1319356472146","客户又经常要即时出片段剪发朋友圈"),
                               ("1319152390808","都可以做到3秒钟启动"),
                               ("1317736532045","两分钟就要断联重新连接一次"),
                               ("1319197429807","升级固件以后就无法正常使用了"))),
        dict(title="Luna Ultra · 分离屏的价值是远机位监看和少沟通",
             body=f"屏幕与构图主题获正向提及 {luna_screen}，其中的分离屏原话具体描述了远机位监看和减少构图确认。延迟、摘屏后部分功能不可用以及切长焦闪断，可能限制单人操作的流畅度，分别保留为个案。",
             evidence=evidence(("1317662066657","解决了出门拍照需要反复和拍摄者确认取景问题"),
                               ("1317285338614","放远机位也能实时看画面、收音"),
                               ("1317603807682","卸下来有些功能切换会不支持"),
                               ("1317285338614","主摄切长焦会闪断"))),
        dict(title="长录和取材中断要分别记录触发条件",
             body="Pocket 3 有舞台拍摄结束时电量接近耗尽、云台限位后中断的个案。Luna Ultra 有长录发热但仍能日常记录的反馈，也有实况文件保存期间无法马上拍下一段的反馈。各条原话对应不同的实测条件。",
             evidence=evidence(("1294050088023","一场到结束基本没电了"),
                               ("1307899624572","外出拍摄时云台频繁弹出限位提示，直接中断拍摄"),
                               ("1317606879752","长时间录制会发热，但不影响日常记录"),
                               ("1317463895825","要保存完之后才能再拍下一个镜头，不能连拍"))),
    ]
    hypotheses = [
        dict(title="必备体验假设 · 单手取机到成功开拍",
             body="旅行随拍和带娃抓拍可用同一项任务验证。Pocket 3 的开箱个案提示，应把首次开拍的存储准备也算进任务。",
             test="分别测开箱首次和已配置冷机两种状态，记录取机到首段成功保存的时间、失败次数和单手完成率。",
             evidence=evidence(("1282340908175","随时抓拍娃的瞬间，单手就能拍"),
                               ("1301934114555","没有内存卡，机身也不自带一点内存，开机不能使用"))),
        dict(title="可靠性假设 · 连续拍完并能交付素材",
             body="面向舞台、活动和家庭重要瞬间，先复测不中断、文件可读及 App 连接三项。当前证据支持确定验测任务，严重个案的普遍性待核实。",
             test="固定机型、固件、分辨率、帧率、室温和供电，分档记录热感、首次警告、实际停录、文件完好和重连耗时。",
             evidence=evidence(("1307899624572","外出拍摄时云台频繁弹出限位提示，直接中断拍摄"),
                               ("1317736532045","两分钟就要断联重新连接一次"))),
        dict(title="差异化假设 · 让一个人完成远机位构图",
             body="Luna Ultra 的可拆屏值得验证是否能减少走回机身和求助他人的次数。远程功能范围、续航和镜头切换是同一任务的限制条件。",
             test="对照机身屏与摘屏两种模式，分别测单人架机构图时间、来回次数、预览延迟、可操作功能、摘屏续航和切镜掉帧。",
             evidence=evidence(("1317285338614","放远机位也能实时看画面、收音"),
                               ("1317603807682","感觉屏幕有些费电，拿下来掉电蛮快"))),
    ]
    data = dict(
        title="口袋云台相机 VOC 报告",
        subtitle="淘宝与天猫｜DJI Osmo Pocket 3、Pocket 4、Insta360 Luna Ultra｜2026-11-30",
        products=panels,
        limitations=[
            "已采集计数为接口返回行数。复筛输入是保存于本地的 2,619 条前置筛选正文。采集阶段未保存的排除正文无法回查。",
            "体验和选购可以重叠。场景未知指缺少明确实际场景，计划场景独立计数。画像仅记录自述或具体行为线索。",
            "三款本地评价的平台评级均为 good。正文中的抱怨单独识别。样本集中于少数 SKU，不代表平台总体或故障率。",
            "同一商品 ID 可同时被标为淘宝和天猫。以 SKU 查看覆盖，两个来源字段不构成独立交叉验证。",
            "指标基于本地规则提取，针对疑似模板、串品和严重问题做了定向抽查。漏标和误标仍可能存在，本轮未由用户盲标校准。",
            "同一评价同一主题只计一次，可同时提到优劣。正向合计包含好评与明确超预期的爽点。报告中的产品需求均为待验证假设。",
        ],
        highlights=findings, sections=sections, hypotheses=hypotheses,
        artifacts=[dict(label=label,path=path) for label,path in [
            ("浏览全部评价及判定","evidence.html"),("筛查明细","prepared.jsonl"),
            ("筛查汇总及输入校验值","prepare-summary.json"),("逐条证据","observations.jsonl"),
            ("主题归并","themes.jsonl"),("质量复核","audit.json"),("复核样本","audit-sample.jsonl"),
            ("可复算分组统计","statistics.json"),("报告数据","report-data.json"),
            ("上游快照汇总","../taobao-camera-voc/coverage.json"),
        ]],
    )
    write_json(out / "report-data.json", data)
    evidence_page(out / "evidence.html", rows, obs)
    render_report(data, out / "report.html")
    print(json.dumps(dict(products=panels, integrity=checked, audit_records=len(audit_rows)), ensure_ascii=False))


if __name__ == "__main__":
    main()
