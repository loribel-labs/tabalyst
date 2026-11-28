// This Source Code Form is subject to the terms of the Mozilla Public
// License, v. 2.0. If a copy of the MPL was not distributed with this
// file, You can obtain one at https://mozilla.org/MPL/2.0/.

// Usage: node tests/browser/insights.cjs insights.html [playwright module]
const { chromium } = require(process.argv[3] || 'playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const { pathToFileURL } = require('node:url');

const artifactsDirectory = process.env.TABALYST_ARTIFACTS_DIR ||
  path.join(os.tmpdir(), 'tabalyst', 'artifacts');

async function checkColumnPage(browser, pagePath, kind, checks) {
  const url = pathToFileURL(pagePath).href;
  for (const [sizeName, width, height] of [
    ['desktop', 1440, 1050],
    ['mobile', 390, 844],
  ]) {
    for (const scheme of ['dark', 'light']) {
      const label = `${kind} ${sizeName} ${scheme}`;
      const context = await browser.newContext({
        viewport: { width, height },
        colorScheme: scheme,
        hasTouch: sizeName === 'mobile',
        isMobile: sizeName === 'mobile',
      });
      const page = await context.newPage();
      const errors = [];
      page.on('pageerror', err => errors.push(err.message));
      page.on('console', msg => {
        if (msg.type() === 'error') errors.push(msg.text());
      });
      await page.goto(url, { waitUntil: 'networkidle' });
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth),
        false,
        `${label}: no sideways scroll`,
      );
      await checks(page, label);
      assert.deepEqual(errors, [], `${label}: console/page errors`);
      if (scheme === 'dark') {
        await fs.mkdir(artifactsDirectory, { recursive: true });
        await page.screenshot({
          path: path.join(artifactsDirectory, `insights-${kind}-${sizeName}.png`),
        });
      }
      await context.close();
    }
  }

  // Blocked CDN fallback: tables remain and chart-msg stays visible.
  const offlineContext = await browser.newContext({ viewport: { width: 1440, height: 1050 } });
  const offlinePage = await offlineContext.newPage();
  await offlinePage.route('**/*', route => {
    const reqUrl = route.request().url();
    if (reqUrl.startsWith('file://')) route.continue();
    else route.abort();
  });
  await offlinePage.goto(url, { waitUntil: 'load' });
  const msgCount = await offlinePage.locator('.chart-msg:not([hidden])').count();
  assert.ok(msgCount >= 1, `${kind} offline: fallback message visible`);
  assert.ok(await offlinePage.locator('.ins-more table.dtable').count() >= 1, `${kind} offline: accessible tables present`);
  await offlineContext.close();
}

(async () => {
  const insightsHtml = path.resolve(process.argv[2]);
  const folder = path.join(path.dirname(insightsHtml), 'insights');
  const datePage = path.join(folder, 'col-23-date-debut.html');
  const categoryPage = path.join(folder, 'col-22-type-contrat.html');
  const textPage = path.join(folder, 'col-17-code-postal.html');
  const textNamePage = path.join(folder, 'col-04-prenom.html');
  const identifierPage = path.join(folder, 'col-02-id-client.html');
  const identifierMissingPage = path.join(folder, 'col-21-id-contrat.html');

  const browser = await chromium.launch({
    headless: true,
    channel: process.env.TABALYST_BROWSER || 'msedge',
  });
  try {
    await checkColumnPage(browser, datePage, 'date', async (page, label) => {
      assert.equal(await page.locator('#over-time').count(), 1, `${label}: #over-time`);
      assert.equal(await page.locator('#grouped-time').count(), 1, `${label}: #grouped-time`);
      assert.equal(await page.locator('#date-deltas').count(), 1, `${label}: #date-deltas`);

      // Check SVG charts rendered by ECharts.
      for (const chartAttr of ['time', 'grouped-time', 'date-delta']) {
        const svgCount = await page.locator(`[data-chart="${chartAttr}"] svg`).count();
        assert.equal(svgCount, 1, `${label}: SVG rendered for ${chartAttr}`);
      }

      // Interactive controls on grouped-time.
      const gDim = page.locator('[data-gtime-dim]');
      if (await gDim.locator('option').count() > 1) {
        await gDim.selectOption('1');
      }
      const stackedBtn = page.locator('[data-gtime-mode] button[data-mode="stacked"]');
      await stackedBtn.click();
      assert.equal(await stackedBtn.getAttribute('aria-pressed'), 'true', `${label}: stacked active`);
      const linesBtn = page.locator('[data-gtime-mode] button[data-mode="lines"]');
      await linesBtn.click();
      assert.equal(await linesBtn.getAttribute('aria-pressed'), 'true', `${label}: lines active`);

      // Interactive controls on date-delta.
      const dDim = page.locator('[data-delta-dim]');
      if (await dDim.locator('option').count() > 1) {
        await dDim.selectOption('1');
      }
      const logBtn = page.locator('[data-delta-ylog]');
      await logBtn.click();
      assert.equal(await logBtn.getAttribute('aria-pressed'), 'true', `${label}: delta log active`);
      assert.equal(await page.locator('[data-chart="date-delta"] svg').count(), 1, `${label}: delta SVG after switch`);

      // Unique section IDs.
      const ids = await page.locator('main > section.panel').evaluateAll(els => els.map(el => el.id));
      assert.equal(new Set(ids).size, ids.length, `${label}: unique section ids`);
    });

    await checkColumnPage(browser, categoryPage, 'category', async (page, label) => {
      assert.equal(await page.locator('#by-category').count(), 1, `${label}: #by-category`);
      assert.equal(await page.locator('#category-over-time').count(), 1, `${label}: #category-over-time`);

      for (const chartAttr of ['cat-bar', 'cat-dist', 'grouped-time']) {
        const svgCount = await page.locator(`[data-chart="${chartAttr}"] svg`).count();
        assert.equal(svgCount, 1, `${label}: SVG rendered for ${chartAttr}`);
      }

      const gDim = page.locator('[data-gtime-dim]');
      if (await gDim.locator('option').count() > 1) {
        await gDim.selectOption('1');
      }
      const stackedBtn = page.locator('[data-gtime-mode] button[data-mode="stacked"]');
      await stackedBtn.click();
      assert.equal(await stackedBtn.getAttribute('aria-pressed'), 'true', `${label}: category stacked active`);

      // Expand table and ensure no horizontal page overflow.
      const firstTable = page.locator('#category-over-time details.ins-more').first();
      await firstTable.locator('summary').click();
      assert.equal(await firstTable.evaluate(el => el.open), true, `${label}: grouped table opens`);
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth),
        false,
        `${label}: no sideways scroll with table open`,
      );
    });

    await checkColumnPage(browser, textPage, 'text-postal', async (page, label) => {
      assert.equal(await page.locator('#text-overview').count(), 1, `${label}: #text-overview`);
      assert.equal(await page.locator('#text-lengths').count(), 1, `${label}: #text-lengths`);
      assert.equal(await page.locator('#text-composition').count(), 1, `${label}: #text-composition`);
      assert.equal(await page.locator('#text-values').count(), 1, `${label}: #text-values`);

      for (const chartAttr of ['text-lengths', 'text-patterns', 'text-chars', 'text-residuals']) {
        const svgCount = await page.locator(`[data-chart="${chartAttr}"] svg`).count();
        assert.equal(svgCount, 1, `${label}: SVG rendered for ${chartAttr}`);
      }

      const lenLogBtn = page.locator('[data-len-ylog]');
      await lenLogBtn.click();
      assert.equal(await lenLogBtn.getAttribute('aria-pressed'), 'true', `${label}: len log active`);
      assert.equal(await page.locator('[data-chart="text-lengths"] svg').count(), 1, `${label}: len SVG after log`);

      const distBtn = page.locator('[data-pat-metric] button[data-metric="dist"]');
      if (await distBtn.count()) {
        await distBtn.click();
        assert.equal(await distBtn.getAttribute('aria-pressed'), 'true', `${label}: pattern distinct active`);
        assert.equal(await page.locator('[data-chart="text-patterns"] svg').count(), 1, `${label}: pattern SVG after toggle`);
      }

      const ids = await page.locator('main > section.panel').evaluateAll(els => els.map(el => el.id));
      assert.equal(new Set(ids).size, ids.length, `${label}: unique section ids`);
    });

    await checkColumnPage(browser, textNamePage, 'text-prenom', async (page, label) => {
      assert.equal(await page.locator('#text-overview').count(), 1, `${label}: #text-overview`);
      assert.equal(await page.locator('#text-values').count(), 1, `${label}: #text-values`);
      assert.equal(await page.locator('[data-chart="text-values"] svg').count(), 1, `${label}: SVG rendered for text-values`);
    });

    await checkColumnPage(browser, identifierPage, 'identifier', async (page, label) => {
      assert.equal(await page.locator('#id-uniqueness').count(), 1, `${label}: #id-uniqueness`);
      assert.equal(await page.locator('#id-duplicates').count(), 1, `${label}: #id-duplicates`);
      assert.equal(await page.locator('#id-structure').count(), 1, `${label}: #id-structure`);

      for (const chartAttr of ['id-uniqueness', 'id-duplicates', 'id-lengths', 'id-patterns', 'id-crosstab']) {
        const svgCount = await page.locator(`[data-chart="${chartAttr}"] svg`).count();
        assert.equal(svgCount, 1, `${label}: SVG rendered for ${chartAttr}`);
      }

      const xModeCount = page.locator('[data-xtab-mode] button[data-mode="count"]');
      await xModeCount.click();
      assert.equal(await xModeCount.getAttribute('aria-pressed'), 'true', `${label}: xtab count mode active`);
      assert.equal(await page.locator('[data-chart="id-crosstab"] svg').count(), 1, `${label}: xtab SVG after mode toggle`);

      const firstTable = page.locator('#id-uniqueness details.ins-more').first();
      await firstTable.locator('summary').click();
      assert.equal(await firstTable.evaluate(el => el.open), true, `${label}: uniqueness table opens`);
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth),
        false,
        `${label}: no sideways scroll with table open`,
      );

      const ids = await page.locator('main > section.panel').evaluateAll(els => els.map(el => el.id));
      assert.equal(new Set(ids).size, ids.length, `${label}: unique section ids`);
    });

    await checkColumnPage(browser, identifierMissingPage, 'identifier-missing', async (page, label) => {
      assert.equal(await page.locator('#id-uniqueness').count(), 1, `${label}: #id-uniqueness`);
      assert.equal(await page.locator('[data-chart="id-uniqueness"] svg').count(), 1, `${label}: SVG rendered for id-uniqueness`);
    });

    console.log('insights browser checks (date, category, text & identifier, desktop & mobile, dark & light, offline CDN) passed');
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
