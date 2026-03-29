import fs from 'fs';
import path from 'path';

describe('Global CSS reset', () => {
  const globalsPath = path.join(__dirname, '..', 'app', 'globals.css');
  const layoutPath = path.join(__dirname, '..', 'app', 'layout.tsx');

  it('app/globals.css exists on disk', () => {
    expect(fs.existsSync(globalsPath)).toBe(true);
  });

  it('body rule includes margin: 0', () => {
    const css = fs.readFileSync(globalsPath, 'utf-8');
    expect(css).toMatch(/body\s*\{[^}]*margin:\s*0/);
  });

  it('body rule includes overflow: hidden', () => {
    const css = fs.readFileSync(globalsPath, 'utf-8');
    expect(css).toMatch(/body\s*\{[^}]*overflow:\s*hidden/);
  });

  it('layout.tsx imports ./globals.css', () => {
    const layout = fs.readFileSync(layoutPath, 'utf-8');
    expect(layout).toMatch(/import\s+['"]\.\/globals\.css['"]/);
  });
});
