"""Collect and filter Taobao/Tmall reviews into per-model local VOC snapshots."""
import argparse
import html
import json
import os
import re
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError

from collect_qovia_reviews import get_page, parse_listing

MODEL = {
    "pocket3": ("DJI Osmo Pocket 3", re.compile(r"(?<!\d)pocket\s*3(?!\d)", re.I)),
    "pocket4": ("DJI Osmo Pocket 4", re.compile(r"(?<!\d)pocket\s*4(?!\s*(?:p|pro|\d))", re.I)),
    "luna-ultra": ("Insta360 Luna Ultra", re.compile(r"luna\s*ultra", re.I)),
}
OTHER_MODEL = re.compile(r"pocket\s*4\s*(?:pro|p)|luna\s*pro", re.I)
EXPERIENCE = re.compile(
    r"画质|成像|清晰|模糊|噪点|夜景|暗光|低光|过曝|色彩|色调|对焦|防抖|稳定|晃|云台|跟拍|追踪|追焦|"
    r"续航|电量|充电|耗电|发热|过热|死机|卡顿|延迟|收音|麦克风|音质|风噪|变焦|长焦|镜头|"
    r"开机|操作|上手|按键|屏幕|监看|遥控|横竖|竖拍|传输|导出|连接|激活|剪辑|内存|存储|"
    r"旅行|旅游|出游|旅拍|拍娃|拍视频|自拍|直播|拍摄|录像|口播|演唱会|运动|vlog|"
    r"便携|携带|轻便|小巧|重量|握持|手感|做工|质感|耐用|防水|进水|配件|摔|磕|坏|故障",
    re.I,
)
NO_EXPERIENCE = re.compile(r"(还没|还未|尚未|没有|没来得及)(开机|拆封|试用|使用|开始用|怎么用|来得及用)|期待使用")
TAGS = re.compile(r"<[^>]*>")


def clean(value):
    return " ".join(TAGS.sub(" ", html.unescape(value or "")).split()).strip()


def review_text(item):
    extra = item.get("followup") or {}
    return "\n".join(value for value in (clean(item.get("text")), clean(extra.get("text"))) if value)


def classify(item, matcher, dedicated=False):
    variant = clean(item.get("sku"))
    generic_kit = dedicated and re.search(r"标准|全能|创作者|旗舰|官方标配|电力套装", variant)
    other_named = any(pattern.search(variant) for _, pattern in MODEL.values() if pattern != matcher)
    if (not matcher.search(variant) and (not generic_kit or other_named)) or OTHER_MODEL.search(variant):
        return "规格无法确认或串品", None, variant
    text = review_text(item)
    if not text:
        return "无正文", None, variant
    if NO_EXPERIENCE.search(text) and not (item.get("followup") or {}).get("text"):
        return "明确尚未使用", None, variant
    if not EXPERIENCE.search(text):
        return "无具体产品体验", None, variant
    return None, text, variant


def fetch(key, listing, number):
    for attempt in range(3):
        try:
            return get_page(key, "taobao", listing, number)
        except HTTPError as exc:
            if exc.code not in {502, 503, 504} or attempt == 2:
                raise
            header = exc.headers.get("Retry-After", "")
            delay = int(header) if header.isdecimal() else 3 * (attempt + 1)
            if delay > 45:
                raise
        except (TimeoutError, URLError):
            if attempt == 2:
                raise
            delay = 3 * (attempt + 1)
        time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODEL)
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--target", type=int, default=2100)
    parser.add_argument("--page-cap", type=int, default=180, help="本轮最多请求的不同页数")
    parser.add_argument("--dedicated", action="append", default=[],
                        help="已由独立商品页确认是单一机型的商品 ID")
    parser.add_argument("--skip-unavailable", type=int, default=0,
                        help="每个商品允许跳过的暂时不可用页数，并保留缺页记录")
    args = parser.parse_args()
    if not 1 <= args.target <= 3000 or args.page_cap < 1:
        parser.error("目标须不超过 3000 条，页数须为正")
    key = os.environ.get("QOVIA_KEY")
    if not key:
        parser.error("请通过本机环境提供 QOVIA_KEY")
    name, matcher = MODEL[args.model]
    listings = {}
    for url in args.urls:
        source, platform, listing, canonical = parse_listing(url)
        if platform != "taobao":
            parser.error("只支持淘宝与天猫")
        listings[listing] = (source, canonical)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "snapshot.json"
    state = json.loads(path.read_text()) if path.exists() else dict(
        product=name, provider="Qovia", reviews=[], pages=[], exclusions={}, coverage=[],
        references=[], progress={})
    if state["product"] != name:
        parser.error("输出目录已有其他型号的数据")
    state["references"] = list({ref["url"]: ref for ref in state["references"] + [
        dict(title=name, url=url) for _, url in listings.values()
    ]}.values())
    seen_id = {row["id"] for row in state["reviews"]}
    seen_text = {" ".join(row["text"].casefold().split()) for row in state["reviews"]}
    excluded = Counter(state["exclusions"])
    state["target"] = args.target

    def save():
        state["exclusions"] = dict(excluded)
        state["coverage"] = [f"{name} · 有效评价 {len(state['reviews'])}/{args.target} · {state['stop']}"]
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)

    calls = 0
    state["stop"] = "可用商品已遍历"
    for listing, (source, url) in listings.items():
        start = state["progress"].setdefault(listing, 1)
        if start is None:
            continue
        gaps = 0
        for page in range(start, 501):
            if len(state["reviews"]) >= args.target or calls >= args.page_cap:
                break
            calls += 1
            try:
                payload = fetch(key, listing, page)
                meta, data = payload.get("meta") or {}, payload.get("data") or {}
                items = data.get("items")
                if meta.get("empty") is True:
                    items = []
                elif data.get("page") != page or not isinstance(items, list):
                    raise ValueError("响应页码不符或缺少评论列表")
            except (OSError, ValueError) as exc:
                state["stop"] = f"商品 {listing} 第 {page} 页：{exc}"
                if isinstance(exc, HTTPError) and exc.code in {502, 503, 504} and gaps < args.skip_unavailable:
                    gaps += 1
                    state["pages"].append(dict(listing=listing, page=page, returned=0,
                                               added=0, error=str(exc), skipped=True))
                    state["progress"][listing] = page + 1
                    save()
                    continue
                save()
                if isinstance(exc, HTTPError) and exc.code in {401, 402, 403, 429}:
                    print(state["coverage"][0], flush=True)
                    return 1
                break

            stats = dict(listing=listing, page=page, returned=len(items), added=0,
                         total=data.get("total"), has_more=data.get("has_more"),
                         charged_usd=meta.get("charged_usd"),
                         trial_calls_remaining=meta.get("trial_calls_remaining"))
            for item in items:
                if len(state["reviews"]) >= args.target:
                    break
                reason, text, variant = classify(item, matcher, listing in args.dedicated)
                review_id = str(item.get("cid") or item.get("id") or "")
                if reason or not review_id:
                    excluded[reason or "缺评价 ID"] += 1
                    continue
                normalized = " ".join(text.casefold().split())
                if review_id in seen_id or normalized in seen_text:
                    excluded["重复 ID 或正文"] += 1
                    continue
                seen_id.add(review_id)
                seen_text.add(normalized)
                state["reviews"].append(dict(id=review_id, text=text, source=source, product=name,
                    url=url, sku=listing, variant=variant, page=page, date=item.get("created_at"),
                    rating_level=item.get("rating_level"), rating=item.get("rating")))
                stats["added"] += 1
            state["pages"].append(stats)
            finished = not items or data.get("has_more") is False
            state["progress"][listing] = None if finished else page + 1
            state["stop"] = (
                "达到有效评价目标" if len(state["reviews"]) >= args.target
                else "接口标记此商品末页" if finished else "采集中"
            )
            save()
            if page <= 2 or page % 10 == 0 or finished:
                print(name, listing, page, stats["added"], len(state["reviews"]), flush=True)
            if finished:
                break
            time.sleep(0.6)
        if len(state["reviews"]) >= args.target or calls >= args.page_cap:
            break
    if len(state["reviews"]) >= args.target:
        state["stop"] = "达到有效评价目标"
    elif calls >= args.page_cap:
        state["stop"] = "达到本轮页数上限"
    save()
    print(state["coverage"][0], flush=True)
    return 0 if len(state["reviews"]) >= args.target else 1


if __name__ == "__main__":
    raise SystemExit(main())
