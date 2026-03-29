import { render, screen } from '@testing-library/react';
import UsernameCircle from '@/app/components/UsernameCircle';

describe('UsernameCircle', () => {
  it('renders without crashing given a displayName prop', () => {
    render(<UsernameCircle displayName="Alice" />);
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('displays the displayName string in the rendered output', () => {
    render(<UsernameCircle displayName="Bob" />);
    expect(screen.getByText('Bob')).toBeInTheDocument();
  });

  it('has role="status" on the container', () => {
    render(<UsernameCircle displayName="Charlie" />);
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('has aria-live="polite" on the container', () => {
    render(<UsernameCircle displayName="Diana" />);
    expect(screen.getByRole('status')).toHaveAttribute('aria-live', 'polite');
  });
});
