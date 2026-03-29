import fs from 'fs';
import path from 'path';

describe('Bundle size documentation', () => {
  it('build record file exists with bundle size entry', () => {
    const reportPath = path.join(process.cwd(), 'docs', 'build-record.md');
    expect(fs.existsSync(reportPath)).toBe(true);
    const content = fs.readFileSync(reportPath, 'utf-8');
    expect(content).toMatch(/First Load JS.*\/.*KB/i);
    expect(content).toMatch(/< 150 KB/i);
  });
});
