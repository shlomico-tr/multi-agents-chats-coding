import fs from 'fs';
import path from 'path';

describe('Global CSS reset', () => {
  const globalsPath = path.join(__dirname, '..', 'app', 'globals.css');
  const layoutPath = path.join(__dirname, '..', 'app', 'layout.tsx');
  let css: string;

  beforeAll(() => {
    css = fs.readFileSync(globalsPath, 'utf-8');
  });

  it('app/globals.css exists on disk', () => {
    expect(fs.existsSync(globalsPath)).toBe(true);
  });

  it('layout.tsx imports ./globals.css', () => {
    const layout = fs.readFileSync(layoutPath, 'utf-8');
    expect(layout).toMatch(/import\s+['"]\.\/globals\.css['"]/);
  });

  describe(':root custom properties', () => {
    it('defines --color-bg', () => {
      expect(css).toMatch(/:root\s*\{[^}]*--color-bg\s*:/s);
    });

    it('defines --color-circle-bg', () => {
      expect(css).toMatch(/:root\s*\{[^}]*--color-circle-bg\s*:/s);
    });

    it('defines --color-circle-text', () => {
      expect(css).toMatch(/:root\s*\{[^}]*--color-circle-text\s*:/s);
    });

    it('defines --circle-size: 150px', () => {
      expect(css).toMatch(/:root\s*\{[^}]*--circle-size\s*:\s*150px/s);
    });
  });

  describe('body styles', () => {
    it('includes margin: 0', () => {
      expect(css).toMatch(/body\s*\{[^}]*margin:\s*0/s);
    });

    it('references var(--color-bg) for background-color', () => {
      expect(css).toMatch(/body\s*\{[^}]*background-color\s*:\s*var\(--color-bg\)/s);
    });

    it('includes font-family with system font stack', () => {
      expect(css).toMatch(/body\s*\{[^}]*font-family\s*:/s);
    });

    it('includes min-height: 100vh', () => {
      expect(css).toMatch(/body\s*\{[^}]*min-height\s*:\s*100vh/s);
    });
  });

  describe('.main class', () => {
    it('includes display: flex', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*display\s*:\s*flex/s);
    });

    it('includes flex-direction: column', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*flex-direction\s*:\s*column/s);
    });

    it('includes align-items: center', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*align-items\s*:\s*center/s);
    });

    it('includes min-height: 100vh', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*min-height\s*:\s*100vh/s);
    });

    it('includes gap: 2rem', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*gap\s*:\s*2rem/s);
    });
  });
});
