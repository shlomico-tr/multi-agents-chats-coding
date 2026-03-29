import { test, expect } from '@playwright/test';
import path from 'path';

test.describe('NFR-07: renders identically with JavaScript disabled', () => {
  const filePath = path.resolve(__dirname, '..', 'index.html');
  const fileUrl = `file://${filePath}`;

  test('page renders fully with JS disabled', async ({ browser }) => {
    const context = await browser.newContext({
      javaScriptEnabled: false,
      viewport: { width: 1280, height: 720 },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();
    await page.goto(fileUrl);

    // 1. <h1> exists with exact text "Hello, World!"
    const h1 = page.locator('h1');
    await expect(h1).toHaveText('Hello, World!');

    // 2. <title> matches the value present in the HTML
    const title = await page.title();
    expect(title).toBe('Hello, World!');

    // 3. Body uses flex centering — verify via computed CSS
    const body = page.locator('body');
    await expect(body).toHaveCSS('display', 'flex');
    await expect(body).toHaveCSS('justify-content', 'center');
    await expect(body).toHaveCSS('align-items', 'center');

    // 4. No <script> tags in the document
    const scriptCount = await page.locator('script').count();
    expect(scriptCount).toBe(0);

    // 5. Verify h1 is visually centered (bounding box vs viewport)
    const h1Box = await h1.boundingBox();
    expect(h1Box).not.toBeNull();
    const viewport = page.viewportSize()!;
    const h1CenterX = h1Box!.x + h1Box!.width / 2;
    const h1CenterY = h1Box!.y + h1Box!.height / 2;
    const viewportCenterX = viewport.width / 2;
    const viewportCenterY = viewport.height / 2;
    // Within ±10% tolerance
    expect(Math.abs(h1CenterX - viewportCenterX)).toBeLessThan(viewport.width * 0.1);
    expect(Math.abs(h1CenterY - viewportCenterY)).toBeLessThan(viewport.height * 0.1);

    // 6. No horizontal scrollbar at 320px — check via screenshot dimensions
    //    (page.evaluate is unavailable with JS disabled, so we verify the
    //    page does not produce content wider than the viewport by checking
    //    the full-page screenshot width matches the viewport width)
    await page.setViewportSize({ width: 320, height: 568 });
    const narrowScreenshot = await page.screenshot({ fullPage: true });
    // If there were horizontal overflow, the full-page screenshot would be wider than 320px
    // We check this via the PNG header: width is at bytes 16-19 (big-endian uint32)
    const pngWidth = narrowScreenshot.readUInt32BE(16);
    expect(pngWidth).toBeLessThanOrEqual(320);

    // Take the final full-page screenshot at standard viewport
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.screenshot({
      path: 'test-results/no-js-disabled.png',
      fullPage: true,
    });

    await context.close();
  });
});
