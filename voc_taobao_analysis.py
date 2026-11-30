"""Reproduce the local Taobao/Tmall pocket-camera VOC analysis and evidence files."""
import argparse
import hashlib
import html
import json
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import voc_camera_rules as rules


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def normalized(text):
    return re.sub(r"[\W_]", "", text.casefold())


def phrases(text, offset=0):
    for m in rules.CLAUSE.finditer(text):
        position = m.start()
        for part in rules.CONTRAST.split(m[0]):
            clean = part.strip()
            if clean:
                yield offset + position + part.index(clean), clean
            position += len(part)


def template_links(rows):
    candidates = defaultdict(set)
    pairs = defaultdict(set)
    for row in rows:
        text = normalized(row["text"])
        if len(text) < 55:
            continue
        key = row["review_key"]
        pairs[key] = text
        for i in range(0, len(text) - 15, 5):
            candidates[text[i:i + 15]].add(key)
    shared = Counter()
    for group in candidates.values():
        if 1 < len(group) <= 15:
            group = sorted(group)
            for i, first in enumerate(group):
                for second in group[i + 1:]:
                    shared[first, second] += 1
    links = defaultdict(set)
    for (first, second), count in shared.items():
        if count < 3:
            continue
        a, b = pairs[first], pairs[second]
        if min(len(a), len(b)) / max(len(a), len(b)) < .76:
            continue
        sim = SequenceMatcher(None, a, b, autojunk=False)
        if sim.quick_ratio() >= .88 and sim.ratio() >= .88:
            links[first].add(second)
            links[second].add(first)
    return links


def feature_sign(clause, feature):
    for hit in feature.finditer(clause):
        around = clause[max(0, hit.start() - 5):min(len(clause), hit.end() + 11)]
        neg = rules.NEG.search(around)
        if neg and neg[0] not in {"发热", "发烫", "烫手", "过热"} and not rules.NO_NEG.search(around[max(0, neg.start() - 6):neg.start()]):
            return "痛点"
        pos = rules.POS.search(around)
        if not pos:
            pos = re.search(r"(?:画质|拍摄效果|色彩|防抖|续航|收音|做工|画面|成像|操作)(?:挺|很|蛮|特别|相当|超)?(?:好|美|稳|方便)(?!像|吧)", around)
        if pos and not re.search(r"不|没|无|未", around[max(0, pos.start() - 2):pos.start()]):
            return "爽点" if rules.DELIGHT.search(clause) else "好评"
    return None


def extract(row, compiled_features):
    observations = []
    original = row["text"]
    text = original.removesuffix(rules.TEMPLATE_FRAGMENT + "。") if str(row["id"]) == "1261287776560" else original
    whole_pre_use = rules.PRE_USE.search(text) and not re.search(r"试了|试用过|试听|试玩|实际用|拍过|试拍|上手试|实拍|拍了", text)

    def add(kind, topic, quote, offset, scope, detail=None):
        if any(o["kind"] == kind and o["topic"] == topic and o["quote"] == quote for o in observations):
            return
        observations.append(dict(observation_id=f"{row['review_key']}.{len(observations)+1:02}",
                                 review_key=row["review_key"], kind=kind, topic=topic, quote=quote,
                                 quote_field="text", span=[offset, offset + len(quote)],
                                 detail=detail or topic, scope=scope, direct=True))

    for offset, clause in phrases(text):
        is_future = bool(rules.PLAN.search(clause))
        is_shopping = bool(rules.SHOPPING.search(clause))
        is_hypothetical = is_future or bool(re.search(r"担心|会不会|怕是|不知道会|尚未|没有遇到", clause))
        if re.search(r"不是新手|已经不是小白", clause):
            pass
        else:
            for name, pattern in rules.PROFILES.items():
                if re.search(pattern, clause, re.I):
                    add("人群线索", name, clause, offset, "purchase" if name == "购买作礼物" else "experience")
        for name, pattern in rules.SCENES.items():
            match = re.search(pattern, clause, re.I)
            if not match or (len(clause) < 5 and not rules.OWN_USE.search(clause)):
                continue
            if is_future or is_shopping or whole_pre_use:
                add("期待", name, clause, offset, "purchase", "计划使用场景")
            elif rules.OWN_USE.search(clause) or re.search(r"(?:走路|户外|运动时|拍娃|带娃|旅游|演唱会).{0,8}(?:拍|稳|清晰|使用|够用)", clause):
                add("场景", name, clause, offset, "experience")
            else:
                add("关注", name, clause, offset, "purchase", "场景关联，实际使用未明确")
        if re.search(r"边走边拍|走路.{0,4}拍|跑动.{0,4}拍", clause) and not is_future and not whole_pre_use:
            add("任务", "移动中取景与拍摄", clause, offset, "experience")
        for kind, topic, pattern in rules.SPECIFIC:
            matched = re.search(pattern, clause, re.I)
            if not matched or rules.NO_NEG.search(clause[max(0, matched.start()-6):matched.start()]):
                continue
            if kind in {"痛点", "后果"} and is_hypothetical:
                continue
            add(kind, topic, clause, offset, "experience")
        for topic, feature in compiled_features.items():
            if not feature.search(clause):
                continue
            sign = feature_sign(clause, feature)
            if (is_shopping or whole_pre_use) and not re.search(r"实际|试了|试拍|试玩|试用过|用过|拍了|拍摄效果|上手试", clause):
                if is_shopping or is_future:
                    add("选购动机" if is_shopping else "期待", topic, clause, offset, "purchase")
                continue
            if sign == "痛点" and is_hypothetical:
                add("关注", topic, clause, offset, "purchase", "关注风险或未来使用，未报告本次发生")
            elif sign:
                add(sign, topic, clause, offset, "experience")
    for kind, topic, quote in rules.SUPPLEMENT.get(str(row["id"]), []):
        assert quote in original, (row["id"], quote)
        add(kind, topic, quote, original.index(quote), "experience", "人工核对的个案观察")
    return observations


def prepare(in_dir, out_dir):
    rows, fetched, provenance = [], {}, []
    model_lookup = rules.MODEL
    for slug, name in model_lookup.items():
        source = in_dir / f"{slug}.json"
        content = source.read_bytes()
        d = json.loads(content)
        fetched[name] = d.get("fetched_rows")
        provenance.append(dict(file=source.as_posix(), sha256=hashlib.sha256(content).hexdigest(),
                               input_rows=len(d["reviews"]), fetched=d.get("fetched_rows")))
        for index, row in enumerate(d["reviews"], 1):
            rows.append({**row, "review_key": f"{slug}-{index:04}", "declared_product": name,
                         "snapshot": source.name, "input_index": index, "evidence_scope": []})
    templates = template_links(rows)
    seen_id, seen_text = {}, {}
    compiled = {topic: re.compile(pattern, re.I) for topic, pattern in rules.FEATURES.items()}
    all_observations = []
    counts = defaultdict(Counter)
    for row in rows:
        product, key, text = row["product"], row["review_key"], row["text"]
        normalized_text = normalized(text)
        variant = row.get("variant") or ""
        id_key = ("taobao-tmall", str(row.get("id")), product)
        exact_key = (product, normalized_text)
        observations = []
        status, reason = "accept", "可定位的产品证据"
        meaningful = normalized(rules.DEFAULT.sub("", text))
        if product != row["declared_product"] or (
            product == rules.MODEL["pocket4"] and re.search(r"\bpocket\s*4\s*p(?:ro)?\b", variant, re.I)
        ) or (
            product == rules.MODEL["luna-ultra"] and re.search(r"\bluna\s*pro\b", variant, re.I)
        ):
            status, reason = "review", "型号或套装冲突"
        elif str(row["id"]) in rules.HOLD:
            status, reason = "review", rules.HOLD[str(row["id"])]
        elif str(row["id"]) != "1261287776560" and rules.TEMPLATE_FRAGMENT in text:
            status, reason = "review", "长段落跨评价复用，独立性待核对"
        elif not meaningful:
            status, reason = "exclude", "默认、空白或无文字内容"
        elif id_key in seen_id or (len(normalized_text) >= 22 and exact_key in seen_text):
            status, reason = "exclude", "重复评价 ID 或正文"
            row["duplicate_of"] = seen_id.get(id_key) or seen_text[exact_key]
        elif re.match(r"^(?:闪迪|雷克沙|金士顿|三星).{0,19}(?:内存卡|存储卡|micro\s*SD)|^(?:保护壳|钢化膜|收纳包|滤镜).{0,8}(?:很好|好用|合适|挺好)", text, re.I) and (
            "适配" in text or "读写" in text or "膜" in text[:8]
        ):
            status, reason = "exclude", "正文主要评价附件"
        elif key in templates:
            status, reason = "review", "长文高度相似，独立性待核对"
            row["template_matches"] = sorted(templates[key])
        elif re.search(r"拍摄无法代替|清晰度无法代替", text):
            status, reason = "review", "多条评价复用异常固定表述"
        else:
            observations = extract(row, compiled)
            if not observations:
                status = "exclude"
                reason = ("未使用且无具体选购证据" if rules.PRE_USE.search(text)
                          else "物流、价格或交易体验为主" if rules.NEUTRAL_SELLER.search(text)
                          else "空泛或缺少可定位产品证据")
        row.update(decision=status, reason=reason)
        if status == "accept":
            all_observations.extend(observations)
            row["evidence_scope"] = sorted({o["scope"] for o in observations})
        seen_id.setdefault(id_key, key)
        seen_text.setdefault(exact_key, key)
        counts[product][status] += 1
    assert sum(sum(v.values()) for v in counts.values()) == len(rows)
    write_jsonl(out_dir / "prepared.jsonl", rows)
    write_jsonl(out_dir / "observations.jsonl", all_observations)
    reasons = {p: dict(Counter(r["reason"] for r in rows if r["product"] == p)) for p in model_lookup.values()}
    write_json(out_dir / "prepare-summary.json", dict(inputs=provenance, rules_version=rules.VERSION,
                model="本地规则批量提取，关键案例人工复核", decisions=counts, reasons=reasons))
    return rows, all_observations, fetched


def merge(observations, out_dir):
    children = defaultdict(list)
    for o in observations:
        group = "表现与体验" if o["kind"] in {"好评", "爽点", "痛点", "后果", "应对"} else (
            "场景任务与选购" if o["kind"] != "人群线索" else "人群线索")
        children[group, o["topic"]].append(o["observation_id"])
    topics = []
    for group in sorted({group for group, _ in children}):
        root = hashlib.sha256(group.encode()).hexdigest()[:10]
        topics.append(dict(theme_id=root, label=group, parent_id=None, observation_ids=[]))
        for (entry_group, name), items in sorted(children.items()):
            if entry_group == group:
                ident = hashlib.sha256((group + "/" + name).encode()).hexdigest()[:10]
                topics.append(dict(theme_id=ident, label=name, parent_id=root, observation_ids=items))
    write_jsonl(out_dir / "themes.jsonl", topics)
    return topics


def integrity(rows, observations, themes):
    keyed = {r["review_key"]: r for r in rows}
    ids = {o["observation_id"] for o in observations}
    assert len(keyed) == len(rows) and len(ids) == len(observations)
    for o in observations:
        r = keyed[o["review_key"]]
        assert r["decision"] == "accept"
        assert r[o["quote_field"]][slice(*o["span"])] == o["quote"]
        assert o["scope"] in r["evidence_scope"]
    topic_ids = {t["theme_id"] for t in themes}
    roots = {t["theme_id"] for t in themes if t["parent_id"] is None}
    all_ids = [o for t in themes for o in t["observation_ids"]]
    assert len(topic_ids) == len(themes) and set(all_ids) == ids and len(all_ids) == len(ids)
    assert all(t["parent_id"] in roots or t["parent_id"] is None for t in themes)
    assert {r["review_key"] for r in rows if r["decision"] == "accept"} == {o["review_key"] for o in observations}
    return {"prepared": len(rows), "observations": len(observations), "themes": len(themes),
            "joined_quote_spans": len(observations)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("runs/taobao-camera-voc"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    rows, observations, _ = prepare(args.input, args.output)
    themes = merge(observations, args.output)
    print(json.dumps(integrity(rows, observations, themes), ensure_ascii=False))


if __name__ == "__main__":
    main()
