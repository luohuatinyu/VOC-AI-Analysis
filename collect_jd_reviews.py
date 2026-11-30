"""Try the public JD review endpoint used by historical GitHub collectors."""
import argparse
import json
import time
from pathlib import Path
from urllib.parse import urlencode

from voc import fetch


def collect(sku, product, limit):
    item_url = f"https://item.jd.com/{sku}.html"
    reviews, pages = {}, []
    stop = "达到指定页数"
    for page in range(limit):
        query = urlencode(dict(productId=sku, score=0, sortType=6, page=page,
                               pageSize=10, isShadowSku=0, fold=1))
        try:
            body = fetch(f"https://club.jd.com/comment/productPageComments.action?{query}")
            try:
                data = json.loads(body)
            except ValueError:
                stop = f"京东返回非 JSON 响应（{len(body)} 字符）"
                if "请稍微再试" in body:
                    stop = "京东返回「活动太火爆，请稍微再试」"
                pages.append(dict(page=page, added=0, error=stop))
                break
            comments = data.get("comments")
            if not isinstance(comments, list):
                raise ValueError("响应缺少 comments 列表")
        except (ValueError, OSError) as exc:
            stop = str(exc)
            pages.append(dict(page=page, added=0, error=stop))
            break
        before = len(reviews)
        for entry in comments:
            key = entry.get("guid") or entry.get("id")
            body = (entry.get("content") or "").strip()
            if key and body:
                reviews.setdefault(str(key), dict(id=str(key), source="京东", product=product,
                    sku=sku, url=item_url, page=page, text=body,
                    rating=entry.get("score"), date=entry.get("creationTime"),
                    variant=entry.get("productColor")))
        added = len(reviews) - before
        pages.append(dict(page=page, listed=len(comments), added=added))
        if not added:
            stop = "当前页没有新增的独立评价正文"
            break
        if page + 1 < limit:
            time.sleep(1.5)
    return dict(coverage=[f"京东 · {product} · {len(reviews)} 条 · {stop}"],
                references=[dict(title=product, url=item_url)], pages=pages,
                stop=stop, reviews=list(reviews.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sku")
    parser.add_argument("product")
    parser.add_argument("--pages", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not args.sku.isascii() or not args.sku.isdigit() or args.pages < 1:
        parser.error("SKU 须为数字，页数须为正数")
    snapshot = collect(args.sku, args.product, args.pages)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(snapshot["coverage"][0])
    raise SystemExit(0 if sum(page["added"] > 0 for page in snapshot["pages"]) >= 2 else 1)
