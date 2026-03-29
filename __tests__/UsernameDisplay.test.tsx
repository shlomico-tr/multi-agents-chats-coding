import { render, screen, fireEvent } from '@testing-library/react';
import UsernameDisplay from '@/app/components/UsernameDisplay';

describe('UsernameDisplay', () => {
  it('renders without crashing', () => {
    render(<UsernameDisplay />);
    expect(screen.getByRole('textbox')).toBeInTheDocument();
    expect(screen.getByRole('status')).toBeInTheDocument();
  });

  it('shows ? when input is empty', () => {
    render(<UsernameDisplay />);
    expect(screen.getByRole('status')).toHaveTextContent('?');
  });

  it('shows username in circle after typing', () => {
    render(<UsernameDisplay />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'alice' } });
    expect(screen.getByRole('status')).toHaveTextContent('alice');
  });

  it('truncates at 20 characters with ellipsis', () => {
    render(<UsernameDisplay />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'abcdefghijklmnopqrstu' } });
    expect(screen.getByRole('status')).toHaveTextContent('abcdefghijklmnopqrst…');
  });

  it('does not truncate at exactly 20 characters', () => {
    render(<UsernameDisplay />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'abcdefghijklmnopqrst' } });
    expect(screen.getByRole('status')).toHaveTextContent('abcdefghijklmnopqrst');
    expect(screen.getByRole('status').textContent).not.toContain('…');
  });

  it('returns to ? when input is cleared', () => {
    render(<UsernameDisplay />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'alice' } });
    expect(screen.getByRole('status')).toHaveTextContent('alice');
    fireEvent.change(input, { target: { value: '' } });
    expect(screen.getByRole('status')).toHaveTextContent('?');
  });
});
