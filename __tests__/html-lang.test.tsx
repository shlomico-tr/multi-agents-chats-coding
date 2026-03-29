import fs from 'fs';
import path from 'path';

describe('index.html accessibility', () => {
  it('has lang="en" on the html element', () => {
    const html = fs.readFileSync(
      path.join(__dirname, '..', 'index.html'),
      'utf-8'
    );
    expect(html).toMatch(/<html\s[^>]*lang="en"/);
  });
});
