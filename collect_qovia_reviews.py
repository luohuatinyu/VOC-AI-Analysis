"""Collect JD or Taobao/Tmall review pages using a Qovia API key."""
import argparse
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


def parse_listing(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port:
        raise ValueError("请输入 HTTPS 商品链接")
    if parsed.hostname == "item.jd.com":
        match = re.fullmatch(r"/([1-9][0-9]{3,19})\.html", parsed.path)
        if match:
            sku = match[1]
            return "京东", "jd", sku, f"https://item.jd.com/{sku}.html"
    if parsed.hostname in {"item.taobao.com", "detail.tmall.com"} and parsed.path == "/item.htm":
        ids = parse_qs(parsed.query).get("id", [])
        if len(ids) == 1 and re.fullmatch(r"[1-9][0-9]{5,19}", ids[0]):
            source = "淘宝" if parsed.hostname == "item.taobao.com" else "天猫"
            return source, "taobao", ids[0], f"https://{parsed.hostname}/item.htm?id={ids[0]}"
    raise ValueError("请输入京东 SKU 链接或包含商品 id 的淘宝/天猫链接")


def get_page(key, platform, listing_id, page, skip_default_reviews=True):
    params = {"page": page}
    if platform == "jd":
        params.update(sku_id=listing_id, only_this_sku="true")
    else:
        params.update(item_id=listing_id, skip_default_reviews=str(skip_default_reviews).lower())
    request = Request(f"https://api.qovia.ai/v1/raw/{platform}/comments?{urlencode(params)}",
                      headers={"Accept": "application/json"})
    request.add_unredirected_header("Authorization", "Bearer " + key)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def collect(key, url, product, pages_limit, skip_default_reviews=True, prior=None):
    source, platform, listing_id, canonical = parse_listing(url)
    prior = prior or {}
    rows = {row["id"]: {**row, "product": product} for row in prior.get("reviews", [])}
    pages = [page for page in prior.get("pages", []) if "error" not in page]
    seen_texts = {" ".join(row["text"].casefold().split()) for row in rows.values()}
    stop = "达到指定请求页数"
    for page in range(len(pages) + 1, pages_limit + 1):
        stats = {"page": page, "added": 0}
        pages.append(stats)
        try:
            if skip_default_reviews:
                result = get_page(key, platform, listing_id, page)
            else:
                result = get_page(key, platform, listing_id, page, skip_default_reviews=False)
            if not isinstance(result, dict):
                raise ValueError("接口响应不是 JSON 对象")
            meta = result.get("meta")
            if not isinstance(meta, dict):
                meta = {}
            stats.update(request_id=result.get("request_id"), charged_usd=meta.get("charged_usd"))
            if meta.get("empty") is True:
                stop = "接口明确返回空结果"
                break
            data = result.get("data")
            if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                raise ValueError("响应缺少逐条评价列表")
            if data.get("page") != page:
                raise ValueError("返回页码与请求页码不符")
        except HTTPError as exc:
            stop = f"接口返回 HTTP {exc.code}"
            stats["error"] = stop
            break
        except (OSError, ValueError) as exc:
            stop = str(exc)
            stats["error"] = stop
            break
        stats.update(received=len(data["items"]), advertised=data.get("total"),
                     total_exact=data.get("total_exact"), max_page=data.get("max_page"),
                     has_more=data.get("has_more"), sku_mismatch=0, missing_text_or_id=0,
                     duplicate_id=0, duplicate_text=0)
        for item in data["items"]:
            if not isinstance(item, dict):
                stats["missing_text_or_id"] += 1
                continue
            if platform == "jd" and item.get("sku_id") and str(item["sku_id"]) != listing_id:
                stats["sku_mismatch"] += 1
                continue
            review_id = str(item.get("cid") or item.get("id") or "")
            main = item.get("text")
            extra = item.get("followup")
            followup = extra.get("text") if isinstance(extra, dict) else None
            text = "\n".join(part.strip() for part in (main, followup)
                             if isinstance(part, str) and part.strip())
            if not review_id or not text:
                stats["missing_text_or_id"] += 1
                continue
            if review_id in rows:
                stats["duplicate_id"] += 1
                continue
            normalized = " ".join(text.casefold().split())
            if normalized in seen_texts:
                stats["duplicate_text"] += 1
            seen_texts.add(normalized)
            rows[review_id] = dict(id=review_id, source=source, product=product, url=canonical,
                                   sku=listing_id, variant=item.get("sku"), page=page, text=text,
                                   followup_text=followup or None, rating=item.get("rating"),
                                   rating_level=item.get("rating_level"), date=item.get("created_at"))
            stats["added"] += 1
        if data.get("has_more") is False or (isinstance(data.get("max_page"), int) and page >= data["max_page"]):
            stop = "接口标记已到可读取末页"
            break
        if not stats["added"]:
            stop = "当前页没有新增的带正文评价 ID"
            break
    reviews = list(rows.values())
    dates = sorted(row["date"][:10] for row in reviews if isinstance(row["date"], str) and row["date"])
    ratings = Counter(str(row["rating"] or row["rating_level"] or "未知") for row in reviews)
    new_pages = sum(p["added"] > 0 for p in pages)
    coverage = [f"{source} · {product} · {new_pages} 页有新增 · {len(reviews)} 个独立评价 ID · "
                f"{len(seen_texts)} 条不同正文 · {stop}。"]
    if dates:
        coverage.append(f"有日期的评价覆盖 {dates[0]} 至 {dates[-1]}，共 {len(dates)} 条。")
    return dict(coverage=coverage, references=[dict(title=product, url=canonical)], provider="Qovia",
                pages=pages, stop=stop, unique_texts=len(seen_texts), ratings=dict(ratings),
                captured_at=datetime.now(timezone.utc).isoformat(), reviews=reviews)


def configured_value(name):
    value = os.getenv(name, "").strip()
    env_file = Path(__file__).with_name(".env")
    if not value and env_file.is_file():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            field, separator, candidate = line.partition("=")
            if separator and field.strip() == name:
                return candidate.strip().strip("'\"")
    return value


def configured_key():
    return configured_value("QOVIA_KEY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--product", required=True)
    parser.add_argument("--pages", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        _, platform, _, _ = parse_listing(args.url)
    except ValueError as exc:
        parser.error(str(exc))
    cap = 100 if platform == "jd" else 500
    if not 1 <= args.pages <= cap:
        parser.error(f"页数须在 1–{cap} 之间")
    key = configured_key()
    if not key:
        parser.error("请先在本机环境配置 QOVIA_KEY")
    snapshot = collect(key, args.url, args.product, args.pages)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "snapshot.json").write_text(json.dumps(snapshot, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
    print("\n".join(snapshot["coverage"]))
    return 0 if sum(page["added"] > 0 for page in snapshot["pages"]) >= 2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
