import { render, screen } from '@testing-library/react';
import React from 'react';

describe('App', () => {
  it('mounts without throwing', () => {
    const App = require('../components/App').default;
    expect(() => render(<App />)).not.toThrow();
  });

  it('shows form slot by default and hides circle slot', () => {
    const App = require('../components/App').default;
    render(<App />);
    expect(screen.getByTestId('form-slot')).toBeInTheDocument();
    expect(screen.queryByTestId('circle-slot')).not.toBeInTheDocument();
  });

  it('shows circle slot when view state is circle', () => {
    const useStateSpy = jest.spyOn(React, 'useState') as jest.Mock;
    const mockSetView = jest.fn();
    const mockSetUsername = jest.fn();

    useStateSpy
      .mockImplementationOnce(() => ['circle', mockSetView])
      .mockImplementationOnce(() => ['', mockSetUsername]);

    const App = require('../components/App').default;
    render(<App />);

    expect(screen.getByTestId('circle-slot')).toBeInTheDocument();
    expect(screen.queryByTestId('form-slot')).not.toBeInTheDocument();

    useStateSpy.mockRestore();
  });

  it('is rendered inside app/page.tsx below the h1', () => {
    const Page = require('../app/page').default;
    const container = document.createElement('div');
    document.body.appendChild(container);
    render(<Page />, { container });

    const heading = screen.getByRole('heading', { level: 1 });
    expect(heading).toBeInTheDocument();
    expect(heading.textContent).toBe('Hello World');

    const formSlot = screen.getByTestId('form-slot');
    expect(formSlot).toBeInTheDocument();

    // App renders after h1 in DOM order
    const h1Position = heading.compareDocumentPosition(formSlot);
    expect(h1Position & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

    document.body.removeChild(container);
  });
});
