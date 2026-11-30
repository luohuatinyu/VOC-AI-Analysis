import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';

const { values: options } = parseArgs({
  options: {
    url: { type: 'string', default: 'https://store.insta360.com/CA/product/luna-series' },
    out: { type: 'string', default: 'runs/insta360-brand-ca' },
    pages: { type: 'string' },
    headed: { type: 'boolean' },
  },
});

const url = new URL(options.url);
const maxPages = options.pages === undefined ? Infinity : Number(options.pages);
if (url.protocol !== 'https:' || url.hostname !== 'store.insta360.com') {
  throw new Error('Expected an HTTPS Insta360 official store URL');
}
if (options.pages !== undefined && (!Number.isSafeInteger(maxPages) || maxPages < 1)) {
  throw new Error('--pages must be a positive integer');
}

const timeout = 15000;
const reviewResponse = response =>
  new URL(response.url()).pathname.endsWith('/review/listReviews');

const reviews = new Map();
const pages = [];
let declaredTotal;
let declaredPages;
let stop = '';
let browser;
try {
  browser = await chromium.launch({ channel: 'chrome', headless: !options.headed });
  const page = await browser.newPage({ locale: 'en-CA' });
  await page.goto(url.href, { waitUntil: 'domcontentloaded', timeout });
  const next = page.locator('li.ant-pagination-next:visible button');
  const openReviews = page.locator('[aria-label^="Show All "][aria-label$="reviews"]').first();
  for (let index = 1; index <= Math.min(maxPages, declaredPages ?? 1); index++) {
    const [response] = await Promise.all([
      page.waitForResponse(reviewResponse, { timeout }),
      (index === 1 ? openReviews : next).click({ timeout }),
    ]);
    if (!response.ok()) {
      throw new Error(`评价页面 ${index} 返回 HTTP ${response.status()}`);
    }
    const { data } = await response.json();
    if (data?.page_number !== index || !Array.isArray(data.list)) {
      throw new Error(`第 ${index} 页返回的评论数据格式异常`);
    }
    declaredTotal ??= data.total_count;
    declaredPages ??= data.total_page;
    let added = 0;
    for (const item of data.list) {
      const id = item.reviewNumber;
      if (!id || reviews.has(id)) continue;
      const variant = item.commodityName || '';
      const model = variant.split('||')[0].trim();
      reviews.set(id, {
        id,
        source: 'Insta360 官方商城',
        product: model ? `Insta360 ${model}` : 'Insta360 未注明型号',
        url: url.href,
        page: index,
        text: typeof item.reviewContent === 'string' ? item.reviewContent.trim() : '',
        title: item.reviewTitle ?? '',
        rating: item.reviewRate,
        date: item.reviewTime ? new Date(item.reviewTime).toISOString() : null,
        variant,
      });
      added++;
    }
    pages.push({ index, returned: data.list.length, added });
  }
  stop = pages.length === declaredPages ? '已到最后一页' : '达到指定页数';
} catch (error) {
  stop = error.message.split('\n')[0];
  process.exitCode = 1;
} finally {
  await browser?.close();
}

const all = [...reviews.values()];
const written = all.filter(review => review.text);
const count = records => Object.fromEntries(
  [...new Set(records.map(review => review.product))].map(product =>
    [product, records.filter(review => review.product === product).length])
);
const coverage = [
  `Insta360 官方商城 · 页数 ${pages.length}/${declaredPages ?? '?'} · 唯一评价 ${all.length}/${declaredTotal ?? '?'} · 有正文 ${written.length} · ${stop}`,
];
const snapshot = {
  coverage,
  references: [{ title: 'Insta360 官方商城商品与评价入口', url: url.href }],
  declaredTotal,
  declaredPages,
  models: count(all),
  modelsWithText: count(written),
  pages,
  stop,
  reviews: all,
};
await mkdir(options.out, { recursive: true });
await writeFile(join(options.out, 'snapshot.json'), JSON.stringify(snapshot, null, 2));
console.log(coverage[0], snapshot.modelsWithText);
