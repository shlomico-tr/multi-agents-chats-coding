const { chromium, firefox, webkit } = require('@playwright/test');
const http = require('http');
const fs = require('fs');
const path = require('path');

const VIEWPORT = { width: 1280, height: 720 };
const BROWSERS = [
  { name: 'chromium', label: 'Chrome (sim.)', engine: 'Chromium', launcher: chromium },
  { name: 'firefox', label: 'Firefox', engine: 'Gecko', launcher: firefox },
  { name: 'webkit', label: 'Safari (sim.)', engine: 'WebKit', launcher: webkit },
];

const ROOT = path.resolve(__dirname, '..');
const SCREENSHOTS_DIR = path.join(ROOT, 'docs', 'cross-browser-screenshots');
const REPORT_PATH = path.join(ROOT, 'docs', 'cross-browser-check.md');

function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const filePath = path.join(ROOT, req.url === '/' ? 'index.html' : req.url);
      if (!fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const content = fs.readFileSync(filePath);
      const ext = path.extname(filePath);
      const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'application/javascript' };
      res.writeHead(200, { 'Content-Type': types[ext] || 'application/octet-stream' });
      res.end(content);
    });
    server.listen(0, '127.0.0.1', () => {
      resolve(server);
    });
  });
}

function rgbToHex(rgb) {
  const match = rgb.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/);
  if (!match) return rgb;
  const [, r, g, b] = match;
  return '#' + [r, g, b].map(v => parseInt(v).toString(16).padStart(2, '0')).join('');
}

async function testBrowser(browserDef, url) {
  const result = {
    label: browserDef.label,
    engine: browserDef.engine,
    centered: 'N/A',
    fontApplied: 'N/A',
    fontSize: 'N/A',
    color: 'N/A',
    noHScroll: 'N/A',
    status: 'SKIP',
    error: null,
    details: {},
  };

  let browser;
  try {
    browser = await browserDef.launcher.launch();
    const context = await browser.newContext({ viewport: VIEWPORT });
    const page = await context.newPage();
    await page.goto(url, { waitUntil: 'networkidle' });

    // Screenshot
    await page.screenshot({
      path: path.join(SCREENSHOTS_DIR, `${browserDef.name}.png`),
      fullPage: true,
    });

    // Assert exactly one h1
    const h1Count = await page.locator('h1').count();
    if (h1Count !== 1) throw new Error(`Expected 1 h1, found ${h1Count}`);

    // Get text content
    const text = await page.locator('h1').textContent();
    if (text !== 'Hello, World!') throw new Error(`h1 text is "${text}", expected "Hello, World!"`);

    // Computed styles
    const computed = await page.locator('h1').evaluate((el) => {
      const s = window.getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      return {
        fontFamily: s.fontFamily,
        fontSize: s.fontSize,
        fontWeight: s.fontWeight,
        color: s.color,
        rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height },
        scrollWidth: document.documentElement.scrollWidth,
        clientWidth: document.documentElement.clientWidth,
        viewportWidth: window.innerWidth,
      };
    });

    result.details = computed;

    // Font size >= 16px
    const fontSizePx = parseFloat(computed.fontSize);
    result.fontSize = computed.fontSize;
    if (fontSizePx < 16) throw new Error(`Font size ${fontSizePx}px < 16px`);

    // Font applied (not default serif/Times)
    const ff = computed.fontFamily.toLowerCase();
    const isDefault = ff.includes('times') && !ff.includes('sans');
    result.fontApplied = isDefault ? 'FAIL' : 'PASS';
    result.details.fontFamily = computed.fontFamily;

    // Color
    result.color = rgbToHex(computed.color);

    // Centering: h1 center within ±10% of viewport center
    const h1Center = computed.rect.x + computed.rect.width / 2;
    const vpCenter = computed.viewportWidth / 2;
    const tolerance = computed.viewportWidth * 0.1;
    const centered = Math.abs(h1Center - vpCenter) <= tolerance;
    result.centered = centered ? 'PASS' : 'FAIL';

    // No horizontal scroll
    const noScroll = computed.scrollWidth <= computed.clientWidth;
    result.noHScroll = noScroll ? 'PASS' : 'FAIL';

    result.status = (centered && !isDefault && fontSizePx >= 16 && result.color === '#1a1a2e' && noScroll) ? 'PASS' : 'FAIL';
  } catch (err) {
    result.error = err.message;
    result.status = 'FAIL';
  } finally {
    if (browser) await browser.close();
  }

  return result;
}

async function main() {
  fs.mkdirSync(SCREENSHOTS_DIR, { recursive: true });

  const server = await startServer();
  const port = server.address().port;
  const url = `http://127.0.0.1:${port}/`;

  console.log(`Static server on ${url}`);

  const results = [];
  for (const b of BROWSERS) {
    console.log(`Testing ${b.label} (${b.engine})...`);
    const r = await testBrowser(b, url);
    results.push(r);
    const icon = r.status === 'PASS' ? 'PASS' : 'FAIL';
    console.log(`  ${icon}: centered=${r.centered} font=${r.fontApplied} size=${r.fontSize} color=${r.color} hscroll=${r.noHScroll}`);
    if (r.error) console.log(`  Error: ${r.error}`);
  }

  // Edge row (same engine as Chromium)
  const chromiumResult = results.find(r => r.engine === 'Chromium');
  const edgeResult = chromiumResult
    ? { ...chromiumResult, label: 'Edge (sim.)', engine: 'Chromium' }
    : { label: 'Edge (sim.)', engine: 'Chromium', centered: 'N/A', fontApplied: 'N/A', fontSize: 'N/A', color: 'N/A', noHScroll: 'N/A', status: 'SKIP (same as Chromium)' };

  const allResults = [...results, edgeResult];

  // Discrepancies
  const discrepancies = [];
  const passed = results.filter(r => r.status === 'PASS');
  if (passed.length < results.length) {
    results.filter(r => r.status !== 'PASS').forEach(r => {
      discrepancies.push(`${r.label}: ${r.error || 'assertion failed'}`);
    });
  }
  // Check for font-family differences
  const families = results.filter(r => r.details.fontFamily).map(r => ({ label: r.label, ff: r.details.fontFamily }));
  const uniqueFamilies = [...new Set(families.map(f => f.ff))];
  const fontNotes = uniqueFamilies.length > 1
    ? `Font family resolved differently across browsers:\n${families.map(f => `  - ${f.label}: ${f.ff}`).join('\n')}`
    : `All browsers resolved the same font family: ${uniqueFamilies[0] || 'N/A'}`;

  // Build report
  const statusIcon = (s) => s === 'PASS' ? 'PASS' : s;
  const tableRows = allResults.map(r =>
    `| ${r.label.padEnd(13)} | ${r.engine.padEnd(8)} | ${r.centered.padEnd(11)} | ${r.fontApplied.padEnd(12)} | ${r.fontSize.padEnd(9)} | ${r.color.padEnd(9)} | ${r.noHScroll.padEnd(11)} | ${r.status === 'PASS' ? '\u2705' : '\u274c'}     |`
  ).join('\n');

  const report = `# Cross-Browser Rendering Check

**Date:** 2026-03-29
**Task:** T3.1 \u2014 Manual cross-browser rendering check
**File tested:** index.html

## Summary

| Browser       | Engine   | h1 Centered | Font Applied | Font Size | Color     | No H-Scroll | Status |
|---------------|----------|-------------|--------------|-----------|-----------|-------------|--------|
${tableRows}

## Discrepancies Found

${discrepancies.length > 0 ? discrepancies.map(d => `- ${d}`).join('\n') : 'None found.'}

## Screenshots

- \`docs/cross-browser-screenshots/chromium.png\`
- \`docs/cross-browser-screenshots/firefox.png\`
- \`docs/cross-browser-screenshots/webkit.png\`

## Notes

- Edge uses the same Chromium/Blink engine as Chrome, so its row mirrors Chrome results.
- ${fontNotes}
- The system font stack (\`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif\`) resolves to platform-native fonts, so the exact rendered font may differ across browsers/OS combinations while still being a valid non-default sans-serif font.
- Flexbox centering (\`display: flex; justify-content: center; align-items: center\`) is universally supported in all tested engines.
- The universal box-model reset (\`* { margin: 0; padding: 0; box-sizing: border-box }\`) ensures consistent layout across browsers.
`;

  fs.writeFileSync(REPORT_PATH, report);
  console.log('\nReport written to docs/cross-browser-check.md');
  console.log('\n' + report);

  server.close();
}

main().catch((err) => {
  console.error('Fatal error:', err);
  process.exit(1);
});
