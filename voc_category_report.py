"""Build a source-backed category report from existing VOC outputs and market research."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import voc_camera_rules as rules
from voc_report import render_report
from voc_taobao_analysis import normalized, write_json, write_jsonl
from voc_taobao_publish import evidence_page, read_rows

MARKET = [
    dict(id="M1", product="Pocket 3", size="标准套装", price=2399, band="¥2,000–2,999",
         basis="大疆中国官网对比区展示起价", url="https://store.dji.com/cn/product/osmo-pocket-4-creator-combo?set_region=CN"),
    dict(id="M2", product="Pocket 4", size="标准套装", price=3199, band="¥3,000–3,999",
         basis="大疆中国官网套装展示价", url="https://store.dji.com/cn/product/osmo-pocket-4-creator-combo?from=events-dji-osmo-pocket-series&set_region=CN"),
    dict(id="M2", product="Pocket 4", size="全能套装", price=4299, band="¥4,000–4,999",
         basis="大疆中国官网套装展示价", url="https://store.dji.com/cn/product/osmo-pocket-4-creator-combo?from=events-dji-osmo-pocket-series&set_region=CN"),
    dict(id="M3", product="Luna Ultra", size="星曜黑标准套餐", price=3999, band="¥3,000–3,999",
         basis="影石中国官网页面显示折后价，划线价 ¥4,729", url="https://store.insta360.com/cn/product/luna-series?c=6767"),
    dict(id="M4", product="Luna Ultra", size="星曜黑续航套餐", price=4558, band="¥4,000–4,999",
         basis="影石中国官网页面显示折后价，划线价 ¥5,268", url="https://store.insta360.com/cn/product/luna-series?c=6822&from=double-eleven"),
]
SPECS = [
    ["Pocket 3", "1 英寸 CMOS，等效 20 mm，常规 4K 最高 60fps", "三轴机械云台，2 英寸旋转屏，机身 179 g", "无内置存储，需 microSD；可接 DJI Mic 2", "S1"],
    ["Pocket 4", "1 英寸堆栈式 CMOS；4K/240fps 限慢动作模式", "三轴机械云台、旋转屏，新增实体按键和升级跟随", "107 GB 可用内存，可扩展 microSD；支持连接两台 DJI 无线麦克风发射器", "M2、S2"],
    ["Luna Ultra", "1 英寸广角 + 1/1.3 英寸长焦，等效 20/60 mm，支持最高 8K/30fps", "三轴云台、可拆 2 英寸屏，机身约 233–235 g", "47 GB 可用内存，可扩展 microSD；支持用分离模块远程监看和收音", "M3、S3"],
]
FORUM = [
    dict(id="F1", product="Pocket 3", topic="停录与文件保全", detail="发帖者报告室内约 18°C、4K30、开启跟随时约 33 分钟停机，短暂休息后再次停机并丢失本段视频。发帖者另述在户外有风、外接电源条件下长录未遇到同样情况。条件变化较大。",
         url="https://www.reddit.com/r/osmopocket/comments/17lfrvf/pocket_3_video_lost_when_overheating_indoor/"),
    dict(id="F2", product="Pocket 3", topic="热感与是否影响拍摄", detail="另一位用户报告 4K30/60 拍摄时云台附近摸起来热，但没有温度警告或停录。支持把热感与中断分开核查。",
         url="https://www.reddit.com/r/osmopocket/comments/1vyqurs/op3_normal_operating_temperature/"),
    dict(id="F3", product="Pocket 4", topic="工作现场快速上手", detail="创作者把机器交给拍摄助手后，对方很快拍到了可用花絮。帖子下另有用户询问不会调色是否能用自动模式。区分实际体验与购前疑问。",
         url="https://www.reddit.com/r/osmopocket/comments/1t8zqsa/pocket_4_is_a_powerhouse_glad_i_didnt_wait_for/"),
    dict(id="F4", product="Luna Ultra", topic="远程监看与竖拍", detail="论坛发帖者关注摘屏竖拍时机身与分离屏预览的尺寸和可读性。远程监看验收应包含横竖屏及实际构图任务。",
         url="https://www.reddit.com/r/Insta360/comments/1v7iw9t/luna_ultra_detached_screen_makes_the_preview/"),
]
JP = {
    "成像与色彩": r"画質|色味|色合い|発色|映像が.{0,5}(?:綺麗|きれい)",
    "便携与握持": r"持ち運|コンパクト|ポケットに|軽(?:量|くて|く、|さ|い|く)|携帯性",
    "走拍稳定与防抖": r"手[ブぶ]レ|ブレにく|ブレな|ぶれな|歩き.{0,8}(?:安定|滑らか)|ジンバル.{0,8}(?:安定|滑らか)",
    "上手与开拍": r"使いやす|使い易|起動.{0,7}(?:早|速)|(?:すぐ|直ぐ)に(?:撮影|録画)|操作.{0,7}(?:簡単|直感)",
    "分离屏与远程构图": r"(?:画面|スクリーン|モニター|リモコン).{0,8}(?:取り外|取外|外せ|分離)|遠隔.{0,7}(?:撮影|操作|確認)|離れた.{0,11}(?:画角|確認|撮影)",
    "长焦与变焦": r"望遠|ズーム|60\s*mm",
    "热感与发热": r"熱く|発熱|熱停止|熱で|温度警告",
}
POSITIVE_CORE = ("成像与色彩", "便携与握持", "走拍稳定与防抖", "上手与开拍",
                 "屏幕与构图", "长焦与变焦", "续航与供电")
PAIN_CORE = ("成像与色彩", "热感与发热", "续航与供电", "云台或机身故障",
             "开拍前需额外准备存储", "手机连接中断", "镜头切换闪断", "分离屏延迟和功能限制")
POSITIVE = {"好评", "爽点"}
PROFILES = ("明确自述新手", "已有设备或换机", "明确自述工作拍摄", "购买作礼物")


def index(rows):
    return {r["review_key"]: r for r in rows}


def section(title, columns, rows):
    return dict(title=title, columns=columns, rows=rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--runs", type=Path, default=Path("runs"))
    args = ap.parse_args()
    base = args.runs / "taobao-voc-report-2026-11-30"
    out = args.runs / "pocket-gimbal-category-voc-2026-11-30"
    out.mkdir(parents=True, exist_ok=True)
    prepared = read_rows(base / "prepared.jsonl")
    observations = read_rows(base / "observations.jsonl")
    previous_audit = json.loads((base / "audit.json").read_text())
    existing = json.loads((base / "report-data.json").read_text())
    source = args.runs / "rakuten-cameras" / "snapshot.json"
    japan_original = json.loads(source.read_text())["reviews"]
    japan, hits, seen_jp = [], defaultdict(set), set()
    for row in japan_original:
        fingerprint = (row["product"], normalized(row["text"]))
        if not fingerprint[1] or fingerprint in seen_jp:
            continue
        seen_jp.add(fingerprint)
        key = f"jp-{len(japan)+1:04}"
        japan.append({**row, "review_key": key, "decision": "accept",
                      "reason": "日本乐天独立正文校验样本，仅用于主题旁证"})
        for name, pattern in JP.items():
            match = re.search(pattern, row["text"], re.I)
            if match:
                hits[row["product"], name].add(key)
    assert len(japan) == 458
    jp_index = index(japan)
    jp_counts = Counter(r["product"] for r in japan)
    all_rows = index(prepared + japan)
    obs_lookup = defaultdict(set)
    for o in observations:
        row = all_rows[o["review_key"]]
        assert row["decision"] == "accept"
        assert o["quote"] == row["text"][slice(*o["span"])]
        obs_lookup[row["product"], o["kind"], o["topic"]].add(row["review_key"])

    def count(product, kinds, label):
        return set().union(*(obs_lookup[product, k, label] for k in kinds))

    data_panels, tests, audiences, cases, numeric = [], [], [], [], []
    accepted = {}
    for panel in existing["products"]:
        p = panel["name"]
        short = p.replace("DJI Osmo ", "").replace("Insta360 ", "")
        cohort = [r for r in prepared if r["product"] == p and r["decision"] == "accept"]
        accepted[p] = {r["review_key"] for r in cohort}
        experience = {r["review_key"] for r in cohort if "experience" in r["evidence_scope"]}
        shopping = {r["review_key"] for r in cohort if "purchase" in r["evidence_scope"]}
        largest_sku, largest_size = Counter(str(r["sku"]) for r in cohort).most_common(1)[0]
        rest = {k for k in experience if str(all_rows[k]["sku"]) != largest_sku}
        assert len(cohort) == panel["accept"] and len(experience) == panel["experience"] and len(shopping) == panel["purchase"]
        assert panel["input"] == panel["accept"] + panel["review"] + panel["exclude"]
        data_panels.append([short, f"{largest_sku}", f"{largest_size}/{len(cohort)}",
                            f"{len(experience)} → {len(rest)}", jp_counts[p]])
        for label in (*POSITIVE_CORE, *[t for t in PAIN_CORE if t not in POSITIVE_CORE]):
            pos = count(p, POSITIVE, label) & experience
            neg = count(p, {"痛点"}, label) & experience
            if not pos and not neg:
                continue
            tests.append([short, label, f"{len(pos)}/{len(experience)}", f"{len(neg)}/{len(experience)}",
                          f"{len(pos & rest)}/{len(rest)}", f"{len(neg & rest)}/{len(rest)}"])
            numeric.append(dict(product=p, topic=label, denominator=len(experience), positive=sorted(pos),
                                negative=sorted(neg), remove_sku=largest_sku, denominator_after=len(rest),
                                positive_after=sorted(pos & rest), negative_after=sorted(neg & rest)))
        for label in ("旅行与外出记录","亲子与家庭记录","Vlog 与内容制作","日常生活记录",
                      "自拍与单人拍摄","演唱会与舞台","活动与商业轻制作"):
            actual = count(p, {"场景"}, label) & experience
            intended = count(p, {"期待","选购动机"}, label) & shopping
            if actual or intended:
                audiences.append([short, label, f"{len(actual)}/{len(experience)}",
                                  f"{len(intended)}/{len(shopping)}"])
        for label in PROFILES:
            found = count(p, {"人群线索"}, label)
            if found:
                cases.append([short, label, f"{len(found)}/{len(cohort)}"])
        for label in ("成像与色彩","便携与握持","续航与供电","存储与存储卡",
                      "上手与开拍","走拍稳定与防抖","屏幕与构图","长焦与变焦"):
            found = count(p, {"选购动机","期待"}, label) & shopping
            if found:
                cases.append([short, "明确选购属性 · " + label, f"{len(found)}/{len(shopping)}"])

    def get(p, label):
        return next(x for x in numeric if x["product"] == p and x["topic"] == label)

    p3,p4,luna = tuple(rules.MODEL.values())
    def ratio(model, label, sign="positive", removed=False):
        item = get(model, label)
        suffix = "_after" if removed else ""
        return f'{len(item[sign+suffix])}/{item["denominator"+suffix]}'

    by_id = {str(r["id"]):r for r in prepared}
    def ref(identifier, quote):
        r = by_id[identifier]
        assert r["decision"] == "accept" and quote in r["text"], (identifier, quote)
        return dict(product=r["product"], sku=r["sku"], key=r["review_key"], quote=quote)

    def jp_ref(model, label, needle=None):
        for key in sorted(hits[model, label]):
            r = jp_index[key]
            if needle and needle not in r["text"]:
                continue
            if needle is None:
                needle = re.search(JP[label], r["text"], re.I)[0]
            return dict(product=model + " · 日本乐天", sku=r["sku"], key=key, quote=needle)
        raise ValueError((model,label,needle))

    cross = [[p.replace("DJI Osmo ", "").replace("Insta360 ", ""), label, f"{len(hits[p,label])}/{jp_counts[p]}"]
             for p in (p3,p4,luna) for label in JP if hits[p,label]]
    bands = Counter(r["band"] for r in MARKET)
    observations_n = len(observations)
    n_scope = sum(p["accept"] for p in existing["products"])
    highlights = [
        dict(title="价格带与产品差异 · 三款跨过约 ¥2,400、¥3,200、¥4,000 三个标准套装价位",
             body="在本次五个公开配置中，Pocket 3 以便携、稳定和上手门槛承担入门锚点。Pocket 4 的加价对应内置存储及拍摄流程升级。Luna Ultra 把远焦段和远机位控制带到更高的标准套装价位。Pocket 4 全能套装与 Luna Ultra 标准套餐的价位重叠，比较时应把收音、远控和供电配齐后的任务成本算在一起。", evidence=[]),
        dict(title="品类基本功 · 成像、好带、走拍稳和上手快",
             body=f"淘系成像与色彩的正向提及分别为 Pocket 3 {ratio(p3,'成像与色彩')}、Pocket 4 {ratio(p4,'成像与色彩')}、Luna Ultra {ratio(luna,'成像与色彩')}。各机型移除最大商品后仍有提及，分别为 {ratio(p3,'成像与色彩',removed=True)}、{ratio(p4,'成像与色彩',removed=True)}、{ratio(luna,'成像与色彩',removed=True)}。日本乐天三款也均出现便携、成像、稳定和易用的主题。优先保证这些基础体验。不同机型的评论占比不作性能比较。",
             evidence=[ref("1282340908175","画质也超出预期，逆光拍脸都能清清楚楚"),
                       ref("1318275142353","防抖拉满，不用后期大幅度防抖")]),
        dict(title="先定义轻量记录者，再看两类高要求场景",
             body="优先目标是第一次用或从手机切换、常做旅行和家庭记录的人。现有证据给出了单手抓拍、出门即拍和减少后期等具体任务。第二类是单人创作者和活动轻制作用户，关注构图、开拍和素材交付。第三类是演唱会等远距离拍摄者，远处主体与不可重拍的瞬间更重要。后两类值得分别测试。画像与场景是已有用户线索，样本中绝大多数人的实际场景或身份未知。",
             evidence=[ref("1282340908175","随时抓拍娃的瞬间，单手就能拍"),
                       ref("1319356472146","客户又经常要即时出片段剪发朋友圈"),
                       ref("1319468872152","目前已拍一场孙燕姿演唱会")]),
        dict(title="Luna Ultra 有差异化信号，强度受渠道集中影响",
             body=f"淘系屏幕与构图正向提及 {ratio(luna,'屏幕与构图')}，去掉最大商品后降为 {ratio(luna,'屏幕与构图',removed=True)}。这是包含屏幕清晰度的宽主题。另有具体原话表明可拆屏减少确认构图，日本乐天也有远机位看画角的反馈。可把分离屏列入差异化验证，当前样本无法估计它对整个品类购买的影响。",
             evidence=[ref("1317662066657","解决了出门拍照需要反复和拍摄者确认取景问题"),
                       ref("1317285338614","放远机位也能实时看画面、收音"),
                       jp_ref(luna,"分离屏与远程构图","離れたところから画角を確認して撮影できる")]),
        dict(title="痛点优先级 · 先保证拍完、保住素材，再减少首次使用摩擦",
             body=f"Pocket 3 热感负向 {ratio(p3,'热感与发热','negative')}，去掉最大商品后仍为 {ratio(p3,'热感与发热','negative',True)}。Luna Ultra 为 {ratio(luna,'热感与发热','negative')}，去掉最大商品后为 {ratio(luna,'热感与发热','negative',True)}。把热感、发热警告、停录、云台限位、文件损失分开。停止录制和丢片即使低频也优先复现。论坛的正常发热个案是必要对照。",
             evidence=[ref("1307899624572","外出拍摄时云台频繁弹出限位提示，直接中断拍摄"),
                       ref("1317606879752","长时间录制会发热，但不影响日常记录"),
                       ref("1301934114555","没有内存卡，机身也不自带一点内存，开机不能使用")]),
    ]
    hypotheses = [
        dict(title="首发款 · 面向旅行与家庭记录的单手口袋云台相机",
             body="核心任务是从口袋取出、单手开拍，走动时获得稳定、可直接分享的短片。标准版先做轻量、快开、走拍稳定、暗光直出、开箱可存储，以及简单的手机导出。¥2,399–3,199 作为标准版竞品锚点，试探价格随整套体验测试调整。首发优先资源给可复现的任务和可靠性。",
             test="安排旅行随拍、带娃抓拍、夜间走拍三项同条件任务。对照手机与三款相机，记录首次可用开拍、单手完成、易用、素材可用和导出成功。价格用标准版与可开拍配齐价分层测试。",
             evidence=[ref("1282340908175","随时抓拍娃的瞬间，单手就能拍"),
                       ref("1301934114555","没有内存卡，机身也不自带一点内存，开机不能使用")]),
        dict(title="产品底线 · 重要瞬间完整录下，异常时素材可恢复",
             body="面向工作活动、舞台和家庭记录，先测实际中断和素材保全，再确定续航及热设计。Pocket 4 的 App 断联另作为交付可靠性项。样本里已出现相关个案，是否是普遍损失仍待测。",
             test="按同温度与固件，设置 4K30/60、跟随开关、供电和静止/走拍。记录 30 与 60 分钟过程中的温度警告、停录、文件可读、预警时间与重连耗时。30/60 分钟是本轮建议的测试档位。",
             evidence=[ref("1307899624572","外出拍摄时云台频繁弹出限位提示，直接中断拍摄"),
                       ref("1317736532045","两分钟就要断联重新连接一次")]),
        dict(title="进阶款 · 远距离、单人拍摄的价值足以支付溢价吗",
             body="把长焦和分离监看作为可独立验证的差异。不在首发把两项同时设为所有用户的必备。以 ¥3,999 标准套餐和约 ¥4,300–4,600 的任务套装作竞品锚点，验证演唱会与单人架机是否有足够刚需。",
             test="对照无长焦、长焦、分离屏三种能力，测远处主体成片率、切镜中断、摘屏预览可读性、有效控制功能和来回走动次数。再测试用户愿意为每项体验多付多少。",
             evidence=[ref("1319468872152","目前已拍一场孙燕姿演唱会"),
                       ref("1317285338614","主摄切长焦会闪断"),
                       ref("1317603807682","卸下来有些功能切换会不支持")]),
    ]
    sources = [
        *[{"label": row["id"] + " · " + row["product"] + " " + row["size"], "url": row["url"]} for row in MARKET],
        {"label":"S1 · DJI Pocket 3 规格","url":"https://www.dji.com/osmo-pocket-3/specs"},
        {"label":"S2 · DJI Pocket 4 快速攻略","url":"https://support.dji.com/help/content?customId=01700043653&lang=zh-CN&paperDocType=ARTICLE&re=CN&spaceId=17"},
        {"label":"S3 · 影石 Luna Ultra 硬件规格","url":"https://onlinemanual.insta360.com/lunaultra/zh-cn/specs/hardware"},
        *[{"label":f'{row["id"]} · {row["product"]} · {row["topic"]}',"url":row["url"]} for row in FORUM],
    ]
    sections = [
        section("01 中国大陆价格带 · 按所核对的五个配置计数，不按销量加权",
                ["价格带","配置数","代表配置"], [[band,n,"、".join(x["product"] + " " + x["size"] for x in MARKET if x["band"]==band)] for band,n in sorted(bands.items())]),
        section("价格观察明细 · 官网展示，含促销快照",
                ["机型","套装","页面价格","口径","出处"], [[r["product"],r["size"], f'¥{r["price"]:,}',r["basis"],r["id"]] for r in MARKET]),
        section("02 产品基本功 · 官方标称与功能配置",
                ["机型","画质与焦段","云台与便携","存储及工作流","出处"], SPECS),
        section("03 样本稳定性 · 移除每款样本最大的单一商品",
                ["机型","纳入最多的商品 ID","该商品纳入 / 全部纳入","体验分母变化","日本乐天去重正文"], data_panels),
        section("04 口碑分布 · 同一评价同主题每方向计一次",
                ["机型","主题","正向 / 全部体验","负向 / 全部体验","正向 / 去最大 SKU","负向 / 去最大 SKU"], tests),
        section("05 场景 · 实际体验与选购期待分开计数",
                ["机型","场景","实际 / 有效体验","明确期待 / 有效选购"], audiences),
        section("06 用户画像线索及明确选购属性 · 仅展示有直接证据的提及",
                ["机型","画像线索或选购属性","提及 / 对应有效分母"], cases),
        section("07 日本乐天旁证 · 同机型主题出现，关键词匹配含各方向",
                ["机型","主题","匹配评论 / 去重正文"], cross),
        section("08 论坛个案 · 用于确认触发条件和反例",
                ["机型","主题","帖子所述","出处"], [[x["product"], x["topic"], x["detail"], x["id"]] for x in FORUM]),
    ]
    data = dict(
        title="口袋云台相机品类研究与产品初步定义",
        subtitle="2026-11-30｜Pocket 3、Pocket 4、Insta360 Luna Ultra｜中国大陆价位 · 淘系 VOC · 日本乐天与论坛旁证",
        definition_first=True,
        products=existing["products"], sources=sources, sections=sections, hypotheses=hypotheses, highlights=highlights,
        limitations=[
            f"主样本是前置筛查后保留的 2,619 条淘系正文。本轮已有决策口径下纳入 {n_scope:,} 条、形成 {observations_n:,} 条逐字证据。采集时未存的拒收正文无法复查。淘宝与天猫使用商品 ID 区分，同号不当作独立来源。",
            "不同机型样本和店铺覆盖不均，而且平台评分字段全部是 good。评分与正文褒贬分别保留。这里的比例都是本批符合条件的评论内提及比例。",
            "日本乐天 458 条去重正文（按机型去除标点后比对），包括短评。狭义词表只检查主题是否出现，分母是各型号独立正文，没有与淘系合并或比较提及率。论坛为四条定向线索，未纳入统计分母。",
            "价格分布基于五个公开可核对配置的页面报价。官方标称、体验和试验指标分别展示。价格区域仅指中国大陆，随套装、时点和优惠变化。",
            "画像只来自自述或具体行为。没有明确场景或身份的评价保留未知。归并用本地规则加重点原文复核，本轮没有用户盲标。",
        ],
        artifacts=[dict(label=label,path=path) for label,path in [
            ("浏览淘系与乐天原文","evidence.html"),("报告自审","self-review.json"),
            ("价格与规格资料记录","market.json"),("论坛个案","forum.json"),
            ("统计及独立样本清单","triangulation.json"),("乐天检查输入","rakuten-snapshot.jsonl"),
            ("淘系前置筛查","../taobao-voc-report-2026-11-30/prepared.jsonl"),
            ("淘系逐条证据","../taobao-voc-report-2026-11-30/observations.jsonl"),
            ("淘系主题归并","../taobao-voc-report-2026-11-30/themes.jsonl"),
            ("淘系阶段审计","../taobao-voc-report-2026-11-30/audit.json"),
            ("报告结构化数据","report-data.json"),
        ]],
    )

    # Publication gate. Reconcile scope, market coverage, every cited quote and file.
    assert previous_audit["release_status"] == "conditional"
    assert len(prepared) == 2619 and len(all_rows) == len(prepared) + len(japan)
    assert jp_counts == {p3:193,p4:141,luna:124}
    assert len(MARKET) == sum(bands.values()) and {r["product"] for r in MARKET} == {"Pocket 3","Pocket 4","Luna Ultra"}
    assert len(FORUM) == len({f["url"] for f in FORUM})
    for stat in numeric:
        for field in ("positive","negative","positive_after","negative_after"):
            keys = stat[field]
            assert len(keys) == len(set(keys))
            assert set(keys) <= accepted[stat["product"]]
            assert all("experience" in all_rows[k]["evidence_scope"] for k in keys)
            if field.endswith("_after"):
                assert all(str(all_rows[k]["sku"]) != stat["remove_sku"] for k in keys)
    for entry in highlights + hypotheses:
        for item in entry["evidence"]:
            assert item["quote"] in all_rows[item["key"]]["text"]
    core = ("成像与色彩","便携与握持","走拍稳定与防抖","上手与开拍")
    for p in (p3,p4,luna):
        for topic in core:
            assert get(p,topic)["positive_after"] and hits[p,topic]
    self_review = dict(
        release_status="conditional",
        result="通过品类研究与产品初步定义用途",
        checked_before_report=True,
        counts={"china_input":len(prepared),"china_accepted":n_scope,"china_quotes":observations_n,
                "japan_unique":len(japan),"forum_cases":len(FORUM),"market_configs":len(MARKET)},
        decisions=[
            "按标准和套装观察构成价格带，保留价格口径。遇到同款不同时点的页面差异，使用同一官网页面的可核对价格，不代入订单成交价。",
            "把产品规格、评价表述和待测假设分开。DJI 4K/240fps注明慢动作模式。",
            "以每个独立评价为单位复算，验证同一评价不会在同一分组同一方向重复计。三款单独去最大商品 ID，不按淘宝与天猫标签制造独立来源。",
            "基础体验在各机型去最大入口后仍见证据，且日本乐天关键词旁证均有对应主题。Luna 可拆屏只作差异化假设，其宽口径屏幕主题受入口影响。",
            "论坛的热感和停录冲突作为测试拆解。体验、购买意向和未知画像单列，低频个案只用于验测优先级。",
            "重点产品推断均挂可定位原话。移除无代表性的用户占比、机型总榜和故障率判断。",
        ],
        known_limits=data["limitations"],
        inputs={f.as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in
                (source,base/"prepared.jsonl",base/"observations.jsonl",base/"audit.json")},
    )
    write_json(out/"self-review.json",self_review)
    write_json(out/"market.json",dict(as_checked="2026-11-30",prices=MARKET,bands=dict(bands),specs=SPECS,sources=sources))
    write_json(out/"forum.json",FORUM)
    write_json(out/"triangulation.json",dict(china=numeric,japan_counts=dict(jp_counts),
               japan_topics=[dict(product=p,topic=t,keys=sorted(keys)) for (p,t),keys in sorted(hits.items())]))
    write_jsonl(out/"rakuten-snapshot.jsonl",japan)
    write_json(out/"report-data.json",data)
    evidence_page(out/"evidence.html",prepared+japan,observations)
    for item in data["artifacts"]:
        assert (out/item["path"]).is_file(), item["path"]
    render_report(data,out/"report.html")
    print(out.resolve())


if __name__ == "__main__":
    main()
