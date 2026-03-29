import { render, screen } from '@testing-library/react';
import { readFileSync } from 'fs';
import { join } from 'path';
import BouncingCircle from '@/app/components/BouncingCircle';
import { truncateUsername } from '@/lib/truncate';

describe('BouncingCircle', () => {
  it('renders without crashing', () => {
    render(<BouncingCircle username="alice" />);
    expect(screen.getByText('alice')).toBeInTheDocument();
  });

  it('displays truncated username for long names (21+ chars)', () => {
    const longName = 'abcdefghijklmnopqrstuvwxyz';
    render(<BouncingCircle username={longName} />);
    expect(screen.getByText(truncateUsername(longName))).toBeInTheDocument();
  });

  it('displays short username as-is', () => {
    render(<BouncingCircle username="bob" />);
    expect(screen.getByText('bob')).toBeInTheDocument();
  });

  it('renders a div as the root element', () => {
    const { container } = render(<BouncingCircle username="alice" />);
    expect(container.firstElementChild!.tagName).toBe('DIV');
  });

  describe('CSS module (.circle class)', () => {
    const css = readFileSync(
      join(__dirname, '..', 'app', 'components', 'BouncingCircle.module.css'),
      'utf-8',
    );

    it('has border-radius: 50% for circle shape', () => {
      expect(css).toMatch(/border-radius:\s*50%/);
    });

    it('enforces minimum 120px width and height', () => {
      expect(css).toMatch(/(min-)?width:\s*120px/);
      expect(css).toMatch(/(min-)?height:\s*120px/);
    });
  });
});
