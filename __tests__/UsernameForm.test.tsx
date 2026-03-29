import { render, screen, fireEvent } from '@testing-library/react';
import { readFileSync } from 'fs';
import { join } from 'path';
import UsernameForm from '@/app/components/UsernameForm';

const cssContent = readFileSync(
  join(__dirname, '..', 'app', 'components', 'UsernameForm.module.css'),
  'utf-8',
);

describe('UsernameForm', () => {
  const defaultProps = {
    onSubmit: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders a text input with label "Username" and a "Submit" button', () => {
    render(<UsernameForm {...defaultProps} />);
    expect(screen.getByLabelText('Username')).toBeInTheDocument();
    expect(screen.getByRole('textbox')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Submit' })).toBeInTheDocument();
  });

  it('displays inline error and does not call onSubmit when submitted empty', () => {
    render(<UsernameForm {...defaultProps} />);
    fireEvent.click(screen.getByRole('button', { name: 'Submit' }));
    expect(screen.getByText('Please enter a username')).toBeInTheDocument();
    expect(defaultProps.onSubmit).not.toHaveBeenCalled();
  });

  it('displays inline error and does not call onSubmit when submitted with whitespace only', () => {
    render(<UsernameForm {...defaultProps} />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: '   ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Submit' }));
    expect(screen.getByText('Please enter a username')).toBeInTheDocument();
    expect(defaultProps.onSubmit).not.toHaveBeenCalled();
  });

  it('calls onSubmit with trimmed username and does not show error for valid input', () => {
    render(<UsernameForm {...defaultProps} />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: '  alice  ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Submit' }));
    expect(defaultProps.onSubmit).toHaveBeenCalledWith('alice');
    expect(screen.queryByText('Please enter a username')).not.toBeInTheDocument();
  });

  it('clears the error after a failed submission followed by a valid submission', () => {
    render(<UsernameForm {...defaultProps} />);
    const input = screen.getByRole('textbox');
    const button = screen.getByRole('button', { name: 'Submit' });

    fireEvent.click(button);
    expect(screen.getByText('Please enter a username')).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'bob' } });
    fireEvent.click(button);
    expect(screen.queryByText('Please enter a username')).not.toBeInTheDocument();
    expect(defaultProps.onSubmit).toHaveBeenCalledWith('bob');
  });

  describe('responsive centering styles', () => {
    it('has a wrapper class that centers the form using flexbox or margin auto', () => {
      expect(cssContent).toMatch(/\.wrapper\s*\{[^}]*(display:\s*flex|margin:\s*0\s+auto)[^}]*\}/s);
    });

    it('constrains form width with max-width and uses full available width', () => {
      expect(cssContent).toMatch(/\.form\s*\{[^}]*width:\s*100%[^}]*\}/s);
      expect(cssContent).toMatch(/\.form\s*\{[^}]*max-width:[^}]*\}/s);
    });

    it('includes padding so content does not overflow at 320px', () => {
      expect(cssContent).toMatch(/\.form\s*\{[^}]*padding:[^}]*\}/s);
    });

    it('applies a warning color (red or orange) to the error class', () => {
      const errorBlock = cssContent.match(/\.error\s*\{[^}]*\}/s)?.[0] ?? '';
      expect(errorBlock).toMatch(/color:\s*#[a-fA-F0-9]{3,8}/);
      const colorMatch = errorBlock.match(/color:\s*(#[a-fA-F0-9]{3,8})/);
      expect(colorMatch).not.toBeNull();
      const hex = colorMatch![1].toLowerCase();
      const r = parseInt(hex.slice(1, 3), 16);
      const g = parseInt(hex.slice(3, 5), 16);
      expect(r).toBeGreaterThan(180);
      expect(g).toBeLessThan(120);
    });
  });
});
