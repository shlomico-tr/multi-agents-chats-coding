import fs from 'fs';
import path from 'path';

describe('Directory scaffolding', () => {
  const root = path.join(__dirname, '..');

  it('components/index.ts exists and is importable', () => {
    const filePath = path.join(root, 'components', 'index.ts');
    expect(fs.existsSync(filePath)).toBe(true);
    expect(() => require('../components')).not.toThrow();
  });

  it('lib/index.ts exists and is importable', () => {
    const filePath = path.join(root, 'lib', 'index.ts');
    expect(fs.existsSync(filePath)).toBe(true);
    expect(() => require('../lib')).not.toThrow();
  });
});
