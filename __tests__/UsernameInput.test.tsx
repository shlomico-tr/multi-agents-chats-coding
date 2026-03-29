import { render, screen, fireEvent } from '@testing-library/react';
import UsernameInput from '@/app/components/UsernameInput';

describe('UsernameInput', () => {
  const defaultProps = {
    id: 'username',
    value: '',
    onChange: jest.fn(),
  };

  it('renders a label with text "Username" and an input element', () => {
    render(<UsernameInput {...defaultProps} />);
    expect(screen.getByLabelText('Username')).toBeInTheDocument();
    expect(screen.getByRole('textbox')).toBeInTheDocument();
  });

  it('links label htmlFor to input id for accessibility', () => {
    render(<UsernameInput {...defaultProps} id="test-id" />);
    const input = screen.getByRole('textbox');
    const label = screen.getByText('Username');
    expect(label).toHaveAttribute('for', 'test-id');
    expect(input).toHaveAttribute('id', 'test-id');
  });

  it('has maxLength attribute equal to 40', () => {
    render(<UsernameInput {...defaultProps} />);
    expect(screen.getByRole('textbox')).toHaveAttribute('maxLength', '40');
  });

  it('calls onChange when typing into the input', () => {
    const handleChange = jest.fn();
    render(<UsernameInput {...defaultProps} onChange={handleChange} />);
    const input = screen.getByRole('textbox');
    fireEvent.change(input, { target: { value: 'alice' } });
    expect(handleChange).toHaveBeenCalledTimes(1);
  });
});
