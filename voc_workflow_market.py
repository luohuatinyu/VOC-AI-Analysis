"""Read explicit public Product JSON-LD for supported listing URLs."""

import re
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

from collect_qovia_reviews import parse_listing
from voc import StructuredData, objects


class ListingRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        try:
            current = parse_listing(request.full_url)
            target = parse_listing(new_url)
        except ValueError:
            return None
        if current[1:3] != target[1:3]:
            return None
        return super().redirect_request(request, fp, code, message, headers, new_url)


def fetch_listing(url):
    request = Request(url, headers={"User-Agent": "VOC-Research/0.1"})
    with build_opener(ListingRedirects()).open(request, timeout=15) as response:
        encoding = response.headers.get_content_charset() or "utf-8"
        raw = response.read(4_000_001)
    if len(raw) > 4_000_000:
        raise ValueError("商品页公开响应过大")
    try:
        return raw.decode(encoding, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def is_product(item):
    types = item.get("@type")
    types = [types] if isinstance(types, str) else types or []
    return isinstance(types, list) and any(
        t in ("Product", "http://schema.org/Product", "https://schema.org/Product")
        for t in types
    )


def public_products(page, url, listing):
    parser = StructuredData()
    parser.feed(page)
    products = [item for item in objects(parser.documents)
                if is_product(item) and isinstance(item.get("name"), str) and item["name"].strip()]
    exact = []
    for item in products:
        for field in ("url", "@id"):
            ref = item.get(field)
            if not isinstance(ref, str):
                continue
            try:
                linked = parse_listing(urljoin(url, ref))
            except ValueError:
                continue
            if linked[1:3] == listing[1:3]:
                exact.append(item)
                break
    if exact:
        return exact

    top = list(parser.documents)
    top.extend(item for doc in parser.documents if isinstance(doc, list) for item in doc)
    top.extend(item for doc in parser.documents
               if isinstance(doc, dict) and isinstance(doc.get("@graph"), list)
               for item in doc["@graph"] if isinstance(item, dict))
    top.extend(doc["mainEntity"] for doc in list(top)
               if isinstance(doc, dict) and isinstance(doc.get("mainEntity"), dict))

    def other_listing(item):
        ref = item.get("url")
        if isinstance(ref, str):
            try:
                return parse_listing(urljoin(url, ref))[1:3] != listing[1:3]
            except ValueError:
                return False
        return False

    return [item for item in products if any(item is node for node in top) and not other_listing(item)]


def explicit_offers(product):
    offers = product.get("offers")
    if not isinstance(offers, list):
        offers = [offers]
    prices = []
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        currency = offer.get("priceCurrency")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            continue
        for field in ("price", "lowPrice", "highPrice"):
            if field not in offer:
                continue
            try:
                amount = Decimal(str(offer[field]))
            except InvalidOperation:
                continue
            if amount.is_finite() and Decimal("0") <= amount <= Decimal("1000000000000"):
                entry = dict(amount=format(amount.normalize(), "f"), currency=currency, field=field)
                if entry not in prices:
                    prices.append(entry)
    return prices


def explicit_specs(product):
    props = product.get("additionalProperty")
    props = props if isinstance(props, list) else [props]
    return [
        {"name": prop["name"].strip()[:80], "value": str(prop["value"]).strip()[:160]}
        for prop in props
        if isinstance(prop, dict) and isinstance(prop.get("name"), str) and prop["name"].strip()
        and type(prop.get("value")) in {str, int, float} and str(prop["value"]).strip()
    ][:6]


def read_listing(url):
    """Return traceable listing facts, or a reason the public page is unavailable."""
    listing = parse_listing(url)
    canonical = listing[3]
    result = dict(name=None, status="missing", details="", url=canonical)
    try:
        page = fetch_listing(canonical)
    except HTTPError as exc:
        if exc.code in {301, 302, 303, 307, 308, 401, 403}:
            result.update(status="inaccessible", details=f"公开商品页需要登录或受访问限制（HTTP {exc.code}）")
        else:
            result.update(status="unavailable", details=f"公开商品页返回 HTTP {exc.code}")
        return result
    except (OSError, ValueError):
        result.update(status="unavailable", details="公开商品页未能读取")
        return result

    products = public_products(page, canonical, listing)
    if not products:
        title = re.search(r"<title\b[^>]*>(.*?)</title>", page, flags=re.I | re.S)
        if title and re.search(r"登录|安全验证|访问受限|sign[ -]?in|log[ -]?in", title[1], flags=re.I):
            result.update(status="inaccessible", details="公开商品页进入登录或验证页面")
        else:
            result["details"] = "公开商品页未提供可关联的 Product JSON-LD"
        return result

    names = {item["name"].strip() for item in products}
    if len(names) != 1:
        result.update(status="ambiguous", details="页面包含多个可能的商品，无法确认所属型号")
        return result
    name = next(iter(names))
    prices = []
    specs = []
    for product in products:
        for price in explicit_offers(product):
            if price not in prices:
                prices.append(price)
        for spec in explicit_specs(product):
            if spec not in specs:
                specs.append(spec)
    specs = specs[:6]
    sku_values = {str(p["sku"]).strip() for p in products if type(p.get("sku")) in {str, int}}
    sku = next(iter(sku_values)) if len(sku_values) == 1 else None
    result.update(name=name, status="observed", sku=sku, prices=prices, specs=specs)
    if len(prices) == 1 and prices[0]["field"] == "price":
        result.update(amount=prices[0]["amount"], currency=prices[0]["currency"])
    labels = {"price": "报价", "lowPrice": "最低报价", "highPrice": "最高报价"}
    observations = [f'{labels[p["field"]]} {p["currency"]} {p["amount"]}' for p in prices[:5]]
    observations.extend(f'{entry["name"]} {entry["value"]}' for entry in specs)
    result["details"] = " · ".join(observations) or "只核实到公开结构化商品名，页面缺少报价和规格"
    return result
