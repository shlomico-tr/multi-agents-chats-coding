import { test, expect } from '@playwright/test';

test.describe('HTML structure and content', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
  });

  test('exactly one h1 with text "Hello, World!"', async ({ page }) => {
    const h1 = page.locator('h1');
    await expect(h1).toHaveCount(1);
    await expect(h1).toHaveText('Hello, World!');
  });

  test('DOCTYPE is html', async ({ page }) => {
    const doctype = await page.evaluate(() => document.doctype?.name ?? '');
    expect(doctype).toBe('html');
  });

  test('title is non-empty', async ({ page }) => {
    const title = await page.title();
    expect(title.length).toBeGreaterThan(0);
  });

  test('meta charset UTF-8 is present', async ({ page }) => {
    const charset = page.locator('meta[charset="UTF-8"]');
    await expect(charset).toHaveCount(1);
  });

  test('meta viewport is present', async ({ page }) => {
    const viewport = page.locator('meta[name="viewport"]');
    await expect(viewport).toHaveCount(1);
  });

  test('no link, script, or img tags', async ({ page }) => {
    expect(await page.locator('link').count()).toBe(0);
    expect(await page.locator('script').count()).toBe(0);
    expect(await page.locator('img').count()).toBe(0);
  });

  test('h1 is centered within ±10% of viewport', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.goto('/');

    const h1Box = await page.locator('h1').boundingBox();
    expect(h1Box).not.toBeNull();
    const vp = page.viewportSize()!;
    const h1CenterX = h1Box!.x + h1Box!.width / 2;
    const h1CenterY = h1Box!.y + h1Box!.height / 2;
    expect(Math.abs(h1CenterX - vp.width / 2)).toBeLessThan(vp.width * 0.1);
    expect(Math.abs(h1CenterY - vp.height / 2)).toBeLessThan(vp.height * 0.1);
  });

  test('h1 font-size is at least 16px', async ({ page }) => {
    const fontSize = await page.locator('h1').evaluate(el =>
      parseFloat(getComputedStyle(el).fontSize)
    );
    expect(fontSize).toBeGreaterThanOrEqual(16);
  });

  test('h1 font-family is not browser default', async ({ page }) => {
    const fontFamily = await page.locator('h1').evaluate(el =>
      getComputedStyle(el).fontFamily
    );
    expect(fontFamily).not.toMatch(/^(serif|"?Times( New Roman)?"?)$/i);
  });

  test('no horizontal scroll at 320px viewport', async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 667 });
    await page.goto('/');
    const hasNoScroll = await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth
    );
    expect(hasNoScroll).toBe(true);
  });

  test('h1 is centered within 10% of viewport width', async ({ page }) => {
    await page.goto('/');
    const h1Box = await page.locator('h1').boundingBox();
    expect(h1Box).not.toBeNull();
    const vp = page.viewportSize()!;
    const h1Center = h1Box!.x + h1Box!.width / 2;
    const vpCenter = vp.width / 2;
    expect(Math.abs(h1Center - vpCenter)).toBeLessThanOrEqual(vp.width * 0.10);
  });
});
