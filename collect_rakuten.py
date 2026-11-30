"""Collect product review pages from Rakuten Japan into a local VOC snapshot."""
import argparse
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from voc import fetch


REVIEW_ROOT = "https://review.rakuten.co.jp/item/1"
DEFAULT_LISTINGS = (
    ("DJI Osmo Pocket 3", "399277_10002009"),
    ("DJI Osmo Pocket 3", "399277_10002016"),
    ("DJI Osmo Pocket 4", "399277_10002613"),
    ("DJI Osmo Pocket 4", "399277_10002614"),
    ("Insta360 Luna Ultra", "407751_10000893"),
)


def read_page(url, listing, number):
    _, marker, state = fetch(url).partition("window.__INITIAL_STATE__ = ")
    if not marker:
        raise ValueError("当前页面未返回评价列表")
    data, _ = json.JSONDecoder().raw_decode(state.lstrip())
    item = data["itemInfo"]
    if f'{item["shopId"]}_{item["itemId"]}' != listing:
        raise ValueError("返回的店铺或商品编号与请求不符")
    if data["ui"]["filters"]["item"]["page"] != number:
        raise ValueError("返回的页码与请求不符")
    reviews = data["reviews"]
    listing_reviews = reviews["itemReviews"]
    return item, listing_reviews["count"], [
        reviews["data"][key] for key in listing_reviews["keys"]
    ]


def collect_listing(product, listing, max_pages):
    base = f"{REVIEW_ROOT}/{listing}"
    batches, advertised, seen, records = [], set(), set(), []
    item = {}
    missing = 0
    stop = "达到指定页数"
    for number in range(1, max_pages + 1):
        url = f"{base}/1.1/" if number == 1 else f"{base}?p={number}"
        try:
            item, total, entries = read_page(url, listing, number)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            stop = str(exc)
            batches.append({"page": number, "url": url, "error": stop})
            break
        advertised.add(total)
        unique_before = len(seen)
        records_before = len(records)
        for entry in entries:
            review_id = entry.get("encryptedRevKey") or entry["key"]
            if review_id in seen:
                continue
            seen.add(review_id)
            body = entry.get("body", "").strip()
            if not body:
                missing += 1
                continue
            records.append({
                "id": review_id,
                "source": "Rakuten 日本",
                "product": product,
                "sku": listing,
                "listing": item["name"],
                "url": url,
                "page": number,
                "text": body,
                "title": entry.get("title", ""),
                "rating": entry.get("rating"),
                "date": entry.get("postDate", "").replace("/", "-"),
                "variant": entry.get("skuInfo", ""),
            })
        batches.append({
            "page": number, "url": url, "advertised": total, "listed": len(entries),
            "new_ids": len(seen) - unique_before, "new_bodies": len(records) - records_before,
        })
        if len(advertised) == 1 and len(seen) == total:
            stop = "已取得页面显示数量的独立评价 ID"
            break
        if not entries or len(seen) == unique_before:
            stop = "当前页没有新增评价 ID"
            break
    available_dates = sorted(record["date"] for record in records if record["date"])
    coverage = {
        "product": product, "sku": listing, "title": item.get("name", listing),
        "listing_url": base, "advertised": sorted(advertised), "unique_ids": len(seen),
        "with_body": len(records), "missing_body": missing, "stop": stop, "pages": batches,
        "ratings": dict(Counter(record["rating"] for record in records if record["rating"] is not None)),
        "variants": dict(Counter(record["variant"] for record in records if record["variant"])),
        "date_start": available_dates[0] if available_dates else None,
        "date_end": available_dates[-1] if available_dates else None,
        "matched_count": len(advertised) == 1 and len(seen) == next(iter(advertised)),
    }
    return coverage, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--listing", nargs=2, action="append", metavar=("PRODUCT", "SHOP_ITEM"),
                        help="商品名和乐天评价页中的编号，可重复")
    parser.add_argument("--pages", type=int, default=10, help="每个商品最多读取的页数")
    parser.add_argument("--out", type=Path, default=Path("runs/rakuten-cameras"))
    args = parser.parse_args()
    listings = args.listing or DEFAULT_LISTINGS
    if args.pages < 1 or any(not re.fullmatch(r"\d+_\d+", sku) for _, sku in listings):
        parser.error("页数需为正整数，商品编号格式为店铺编号_商品编号")
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(collect_listing, product, sku, args.pages) for product, sku in listings]
        results = [future.result() for future in futures]

    notes, references, coverage, records = [], [], [], []
    for item, rows in results:
        dates = f'{item["date_start"]} 至 {item["date_end"]}' if item["date_start"] else "无日期"
        counts = "/".join(map(str, item["advertised"])) or "未知"
        note = (f'{item["product"]} · {item["sku"]} · 页面显示 {counts} 条 · '
                f'独立评价 ID {item["unique_ids"]} 个 · 正文 {item["with_body"]} 条 · '
                f'{dates} · {item["stop"]}。')
        print(note)
        notes.append(note)
        references.append({"url": item["listing_url"], "title": item["title"]})
        coverage.append(item)
        records.extend(rows)

    snapshot = {"coverage": notes, "references": references, "listings": coverage, "reviews": records}
    args.out.mkdir(parents=True, exist_ok=True)
    location = args.out / "snapshot.json"
    location.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(location.resolve())
    return 0 if all(item["matched_count"] and item["with_body"] > 0 for item in coverage) else 1


if __name__ == "__main__":
    raise SystemExit(main())
