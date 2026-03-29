import { render, screen, fireEvent } from '@testing-library/react';
import UsernameForm from '@/app/components/UsernameForm';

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
});
