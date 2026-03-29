import { test, expect } from '@playwright/test';
import path from 'path';

test('no horizontal scrollbar at 320px viewport', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 });

  const filePath = path.resolve(__dirname, '..', 'index.html');
  await page.goto(`file://${filePath}`);

  const { scrollWidth, clientWidth } = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));

  expect(scrollWidth, `scrollWidth (${scrollWidth}) should not exceed clientWidth (${clientWidth})`).toBeLessThanOrEqual(clientWidth);
});

test('layout is horizontally centered at 1920px viewport', async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });

  const filePath = path.resolve(__dirname, '..', 'index.html');
  await page.goto(`file://${filePath}`);

  const mainBox = await page.locator('.main').boundingBox();
  expect(mainBox).not.toBeNull();
  if (mainBox) {
    // Main element should not be flush to the left edge
    const leftGap = mainBox.x;
    const rightGap = 1920 - (mainBox.x + mainBox.width);
    // Centered means left and right gaps are roughly equal (within 5px tolerance)
    expect(Math.abs(leftGap - rightGap)).toBeLessThanOrEqual(5);
  }
});
