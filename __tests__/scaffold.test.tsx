import { render, screen } from '@testing-library/react';
import fs from 'fs';
import path from 'path';

describe('Next.js scaffold', () => {
  describe('app/layout.tsx', () => {
    it('exports a default component that renders <html lang="en"> with <body>', () => {
      const Layout = require('../app/layout').default;
      const container = document.createElement('div');
      const { unmount } = render(
        <Layout>
          <div>child</div>
        </Layout>,
        { container }
      );
      const html = container.querySelector('html');
      expect(html).toBeTruthy();
      expect(html!.getAttribute('lang')).toBe('en');
      expect(html!.querySelector('body')).toBeTruthy();
      unmount();
    });
  });

  describe('app/page.tsx', () => {
    it('exports a default component that renders <h1>Hello World</h1>', () => {
      const Page = require('../app/page').default;
      const container = document.createElement('div');
      document.body.appendChild(container);
      render(<Page />, { container });
      const heading = screen.getByRole('heading', { level: 1 });
      expect(heading).toBeInTheDocument();
      expect(heading.textContent).toBe('Hello World');
      document.body.removeChild(container);
    });
  });

  describe('package.json', () => {
    it('includes next in dependencies at version 14.x or higher', () => {
      const pkg = JSON.parse(
        fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf-8')
      );
      expect(pkg.dependencies).toHaveProperty('next');
      const version = pkg.dependencies.next.replace(/[\^~>=<]/g, '');
      const major = parseInt(version.split('.')[0], 10);
      expect(major).toBeGreaterThanOrEqual(14);
    });
  });

  describe('tsconfig.json', () => {
    it('is valid JSON and includes jsx in compilerOptions', () => {
      const raw = fs.readFileSync(
        path.join(__dirname, '..', 'tsconfig.json'),
        'utf-8'
      );
      const tsconfig = JSON.parse(raw);
      expect(tsconfig.compilerOptions).toHaveProperty('jsx');
    });
  });
});
