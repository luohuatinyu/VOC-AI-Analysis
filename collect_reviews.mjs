import { chromium } from "playwright";
import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { parseArgs } from "node:util";

const { values: options } = parseArgs({
  options: {
    url: { type: "string" },
    product: { type: "string" },
    out: { type: "string" },
    pages: { type: "string", default: "10" },
    headed: { type: "boolean" },
  },
});

const limit = Number(options.pages);
if (!options.url || !options.product || !options.out || !Number.isSafeInteger(limit) || limit < 1) {
  throw new Error("Usage: node collect_reviews.mjs --url URL --product NAME --out DIR [--pages 10] [--headed]");
}
const url = new URL(options.url);
const amazon = url.hostname === "www.amazon.com";
const bestBuy = url.hostname === "www.bestbuy.com";
if (url.protocol !== "https:" || (!amazon && !bestBuy && url.hostname !== "www.bhphotovideo.com")) {
  throw new Error("Expected an Amazon US, Best Buy US or B&H HTTPS review URL");
}

const source = amazon ? "Amazon US" : bestBuy ? "Best Buy US" : "B&H";
const parsedStart = Number(url.searchParams.get("page") || "1");
const bestBuyStart = Number.isSafeInteger(parsedStart) && parsedStart > 0 ? parsedStart : 1;
const selectors = amazon ? {
  card: '[data-hook="review"]',
  text: '[data-hook="review-body"]',
  title: '[data-hook="review-title"]',
  rating: '[data-hook="review-star-rating"], [data-hook="cmps-review-star-rating"]',
  date: '[data-hook="review-date"]',
  next: '.a-pagination .a-last:not(.a-disabled) a',
} : bestBuy ? {
  card: "#stand-alone-review-list > li",
  text: "p.whitespace-pre-wrap",
  title: "h4",
  rating: ":scope > .sr-only",
  date: "time",
  next: '.pagination button[aria-label="Next page"]:not(:disabled)',
} : {
  card: '[itemtype$="/Review"], .bv-content-item, .bv-review',
  text: '[itemprop="reviewBody"], .bv-content-summary-body-text, .bv-review-text',
  title: '[itemprop="name"], .bv-content-title',
  rating: '[itemprop="ratingValue"], .bv-rating-stars-container, .bv-rating-stars',
  date: '[itemprop="datePublished"], .bv-content-datetime',
  next: 'button.bv-content-btn-pages-next:not(:disabled), a.bv-content-btn-pages-next, .bv-content-pagination button[aria-label*="Next"]:not(:disabled)',
};

const browser = await chromium.launch({ channel: "chrome", headless: !options.headed });
const rows = new Map();
const pages = [];
let stop = "未开始";
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(10000);
  let response = await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 20000 });
  pages.push({ url: page.url(), status: response?.status(), title: await page.title() });
  if (amazon && (response?.status() ?? 200) < 400) {
    const continueShopping = page.getByRole("button", { name: "Continue shopping", exact: true });
    if (await continueShopping.count() === 1 && await continueShopping.isVisible()) {
      await continueShopping.click();
      await page.waitForLoadState("domcontentloaded");
      if (new URL(page.url()).pathname === "/") {
        response = await page.goto(url.href, { waitUntil: "domcontentloaded", timeout: 20000 });
        pages.push({ url: page.url(), status: response?.status(), title: await page.title() });
      }
    }
    const allReviews = page.getByRole("link", { name: /see (all|more) reviews/i }).first();
    if (!url.pathname.startsWith("/product-reviews/") && await allReviews.isVisible()) {
      await allReviews.click();
      await page.waitForLoadState("domcontentloaded");
    }
  }
  if ((response?.status() ?? 200) >= 400) {
    stop = `商品评价入口返回 HTTP ${response.status()}`;
  } else {
    if (!amazon && !bestBuy) {
      await page.getByRole("link", { name: /^Reviews \d+$/i }).first().click({ timeout: 4000 }).catch(() => {});
    }
    const cards = page.locator(selectors.card).filter({ has: page.locator(selectors.text) });
    let previous = "";
    const waitForNewReviews = (timeout) => page.waitForFunction(({ selectors, previous }) => {
      const texts = [...document.querySelectorAll(selectors.card)]
        .map(card => card.querySelector(selectors.text)?.textContent.trim()).filter(Boolean);
      return texts.length && JSON.stringify(texts) !== previous;
    }, { selectors, previous }, { timeout }).then(() => true, () => false);
    const goToBestBuyPage = async (index) => {
      const nextPage = new URL(page.url());
      nextPage.searchParams.set("page", String(index));
      const nextResponse = await page.goto(nextPage.href, { waitUntil: "domcontentloaded" });
      if ((nextResponse?.status() ?? 200) >= 400) {
        throw new Error(`下一页返回 HTTP ${nextResponse.status()}`);
      }
    };
    for (let index = 1; index <= limit; index++) {
      let changed = await waitForNewReviews(bestBuy && index > 1 ? 4500 : 12000);
      const sitePage = bestBuyStart + index - 1;
      if (!changed && bestBuy && index > 1 && new URL(page.url()).searchParams.get("page") !== String(sitePage)) {
        const range = pages.at(-1).range;
        if (range && range[1] < range[2]) {
          await goToBestBuyPage(sitePage);
          changed = await waitForNewReviews(10000);
        }
      }
      if (!changed) {
        stop = index === 1 ? "页面没有加载可识别的评价正文" : "点击下一页后未检测到不同的评价正文";
        pages.push({ url: page.url(), title: await page.title(), visible: 0 });
        break;
      }
      const entries = await cards.evaluateAll((elements, { selectors, bestBuy }) => elements.map(card => {
        const field = (key) => {
          const node = card.querySelector(selectors[key]);
          return node?.getAttribute("content") || node?.getAttribute("datetime") ||
            node?.getAttribute("aria-label") || node?.textContent.trim() || "";
        };
        const reviewLink = bestBuy ? card.querySelector('a[href*="/reviews/submission/"][href*="/review/"]') : null;
        const badges = bestBuy ? [...card.querySelectorAll("button")].map(button => button.textContent.trim()) : [];
        return {
          id: reviewLink?.getAttribute("href").split("/").at(-1) || card.getAttribute("data-review-id") || card.id,
          text: field("text"), title: field("title"), rating: field("rating"), date: field("date"),
          ...(bestBuy ? {
            incentivized: badges.includes("Incentivized"),
            verified_purchase: badges.includes("Verified Purchaser"),
          } : {}),
        };
      }), { selectors, bestBuy });
      previous = JSON.stringify(entries.map(row => row.text).filter(Boolean));
      let added = 0;
      for (const entry of entries) {
        if (!entry.text) continue;
        const key = entry.id || createHash("sha256").update(entry.text.replace(/\s+/g, " ").trim()).digest("hex");
        if (rows.has(key)) continue;
        rows.set(key, { ...entry, id: key, source, product: options.product, url: page.url(), page: index });
        added++;
      }
      const next = page.locator(selectors.next).first();
      if (bestBuy && index < limit && added) await next.waitFor({ state: "visible", timeout: 4000 }).catch(() => {});
      const range = bestBuy ? await page.locator("body")
        .innerText().then(text => text.match(/([\d,]+)\s*[-–]\s*([\d,]+)\s+of\s+([\d,]+)\s+reviews/i)?.slice(1).map(value => Number(value.replaceAll(",", "")))) : undefined;
      pages.push({ index, url: page.url(), visible: entries.length, added, range });
      if (!added) { stop = "当前页没有新增评价"; break; }
      if (index === limit) { stop = "达到设置的页数"; break; }
      if (!(await next.count()) || !(await next.isVisible()) || await next.getAttribute("aria-disabled") === "true") {
        if (bestBuy && range && range[1] < range[2]) {
          await goToBestBuyPage(sitePage + 1);
          continue;
        }
        stop = "页面没有可用的下一页控件";
        break;
      }
      await next.click();
      if (bestBuy) await page.waitForTimeout(600);
    }
  }
} catch (error) {
  stop = error.message.split("\n")[0];
} finally {
  await browser.close();
}

const coverage = [`${source} · ${options.product} · 取得 ${rows.size} 条去重评价 · ${stop}`];
await mkdir(options.out, { recursive: true });
await writeFile(`${options.out}/snapshot.json`, JSON.stringify({
  coverage, references: [{ title: "商品评价入口", url: url.href }], pages, stop, reviews: [...rows.values()],
}, null, 2));
console.log(coverage[0]);
if (pages.filter(p => p.added > 0).length < 2) process.exitCode = 1;
