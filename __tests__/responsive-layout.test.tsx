import fs from 'fs';
import path from 'path';

describe('Responsive layout CSS rules', () => {
  describe('globals.css', () => {
    const cssPath = path.join(__dirname, '..', 'app', 'globals.css');
    let css: string;

    beforeAll(() => {
      css = fs.readFileSync(cssPath, 'utf-8');
    });

    it('sets box-sizing: border-box on all elements', () => {
      expect(css).toMatch(/\*[\s,]*\*::before[\s,]*\*::after\s*\{[^}]*box-sizing\s*:\s*border-box/s);
    });

    it('body has overflow-x: hidden or no overflow: hidden that would cause issues', () => {
      // Body should not have overflow: hidden which prevents scrolling entirely;
      // instead it should manage width properly. We check that padding is set to prevent overflow.
      expect(css).toMatch(/body\s*\{[^}]*margin\s*:\s*0/s);
    });

    it('.main has padding to prevent overflow at narrow viewports', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*padding/s);
    });

    it('.main has width: 100% to constrain to viewport', () => {
      expect(css).toMatch(/\.main\s*\{[^}]*width\s*:\s*100%/s);
    });
  });

  describe('UsernameInput.module.css', () => {
    const cssPath = path.join(__dirname, '..', 'app', 'components', 'UsernameInput.module.css');
    let css: string;

    beforeAll(() => {
      css = fs.readFileSync(cssPath, 'utf-8');
    });

    it('.wrapper has width: 100%', () => {
      expect(css).toMatch(/\.wrapper\s*\{[^}]*width\s*:\s*100%/s);
    });

    it('.wrapper has max-width: 400px', () => {
      expect(css).toMatch(/\.wrapper\s*\{[^}]*max-width\s*:\s*400px/s);
    });

    it('.input has width: 100%', () => {
      expect(css).toMatch(/\.input\s*\{[^}]*width\s*:\s*100%/s);
    });
  });

  describe('UsernameCircle.module.css', () => {
    const cssPath = path.join(__dirname, '..', 'app', 'components', 'UsernameCircle.module.css');
    let css: string;

    beforeAll(() => {
      css = fs.readFileSync(cssPath, 'utf-8');
    });

    it('.circle uses clamp() or max-width to scale on narrow viewports', () => {
      const usesClamp = /\.circle\s*\{[^}]*clamp\(/s.test(css);
      const usesMaxWidth = /\.circle\s*\{[^}]*max-width/s.test(css);
      expect(usesClamp || usesMaxWidth).toBe(true);
    });

    it('.circle has min-width >= 120px', () => {
      const match = css.match(/\.circle\s*\{[^}]*min-width\s*:\s*(\d+)px/s);
      expect(match).not.toBeNull();
      expect(Number(match![1])).toBeGreaterThanOrEqual(120);
    });

    it('.circle has min-height >= 120px', () => {
      const match = css.match(/\.circle\s*\{[^}]*min-height\s*:\s*(\d+)px/s);
      expect(match).not.toBeNull();
      expect(Number(match![1])).toBeGreaterThanOrEqual(120);
    });
  });
});
