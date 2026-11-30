"""Read public JD leaderboard review cards that carry a review permalink."""
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from voc import fetch


class RankPage(HTMLParser):
    def __init__(self, url):
        super().__init__()
        self.url = url
        self.products = {}
        self.reviews = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        attrs = dict(attrs)
        link = urljoin(self.url, attrs.get("href", ""))
        host, path = urlsplit(link).hostname, urlsplit(link).path
        title = attrs.get("title", "").strip()
        if host == "item.jd.com" and path.endswith(".html") and title:
            self.products[path[1:-5]] = title
        if host == "club.jd.com" and path.startswith("/repay/") and title:
            sku = path.split("/")[-1].split("_", 1)[0]
            self.reviews.append((sku, link, title.strip("\ufffc")))


def read_rank(url):
    parser = RankPage(url)
    parser.feed(fetch(url))
    for sku, link, text in parser.reviews:
        if sku in parser.products:
            yield dict(sku=sku, url=link, text=text, listing=parser.products[sku], page=url)


def collect_cards(urls):
    from concurrent.futures import ThreadPoolExecutor

    def load(url):
        try:
            return url, list(read_rank(url)), None
        except OSError as exc:
            return url, [], str(exc)

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(load, urls))
