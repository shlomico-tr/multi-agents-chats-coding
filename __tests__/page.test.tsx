import { render, screen } from '@testing-library/react';

describe('app/page.tsx', () => {
  it('renders an h1 with "Hello World"', () => {
    const Page = require('../app/page').default;
    render(<Page />);

    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading).toHaveTextContent('Hello World');
  });

  it('wraps content in a centered <main> element with .main class', () => {
    const Page = require('../app/page').default;
    const { container } = render(<Page />);

    const main = container.querySelector('main');
    expect(main).toBeInTheDocument();
    expect(main!.classList.contains('main')).toBe(true);
  });

  it('renders the App component below the heading', () => {
    const Page = require('../app/page').default;
    render(<Page />);

    const heading = screen.getByRole('heading', { level: 1 });
    const formSlot = screen.getByTestId('form-slot');

    // App renders after h1 in DOM order
    const position = heading.compareDocumentPosition(formSlot);
    expect(position & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('does not use "use client" (server component)', () => {
    const fs = require('fs');
    const source = fs.readFileSync(
      require('path').resolve(__dirname, '../app/page.tsx'),
      'utf8'
    );
    expect(source).not.toMatch(/['"]use client['"]/);
  });
});
