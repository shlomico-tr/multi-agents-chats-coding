import { metadata, viewport } from '../app/layout';

describe('RootLayout metadata', () => {
  it('has title "Hello World"', () => {
    expect(metadata.title).toBe('Hello World');
  });

  it('has a non-empty description', () => {
    expect(typeof metadata.description).toBe('string');
    expect((metadata.description as string).length).toBeGreaterThan(0);
  });
});

describe('RootLayout viewport', () => {
  it('sets width to device-width', () => {
    expect(viewport.width).toBe('device-width');
  });

  it('sets initialScale to 1', () => {
    expect(viewport.initialScale).toBe(1);
  });
});

describe('RootLayout globals.css import', () => {
  it('imports globals.css in layout.tsx', () => {
    const fs = require('fs');
    const layoutSource = fs.readFileSync(
      require('path').resolve(__dirname, '../app/layout.tsx'),
      'utf-8'
    );
    expect(layoutSource).toContain("import './globals.css'");
  });
});
