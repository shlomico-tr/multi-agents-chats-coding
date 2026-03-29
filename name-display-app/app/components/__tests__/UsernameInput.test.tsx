import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import UsernameInput from "../UsernameInput";

describe("UsernameInput", () => {
  const defaultProps = {
    id: "username",
    value: "",
    onChange: jest.fn(),
  };

  it("renders a label with text 'Enter your username'", () => {
    render(<UsernameInput {...defaultProps} />);
    expect(screen.getByText("Enter your username")).toBeInTheDocument();
  });

  it("renders an input element", () => {
    render(<UsernameInput {...defaultProps} />);
    expect(screen.getByLabelText("Enter your username")).toBeInTheDocument();
  });

  it("links the label to the input via htmlFor/id", () => {
    render(<UsernameInput {...defaultProps} id="test-id" />);
    const input = screen.getByLabelText("Enter your username");
    expect(input).toHaveAttribute("id", "test-id");
  });

  it("sets maxLength to 40 on the input", () => {
    render(<UsernameInput {...defaultProps} />);
    const input = screen.getByLabelText("Enter your username");
    expect(input).toHaveAttribute("maxLength", "40");
  });

  it("sets autoComplete to off on the input", () => {
    render(<UsernameInput {...defaultProps} />);
    const input = screen.getByLabelText("Enter your username");
    expect(input).toHaveAttribute("autoComplete", "off");
  });

  it("displays the provided value", () => {
    render(<UsernameInput {...defaultProps} value="Alice" />);
    const input = screen.getByLabelText("Enter your username") as HTMLInputElement;
    expect(input.value).toBe("Alice");
  });

  it("calls onChange when the user types", async () => {
    const onChange = jest.fn();
    render(<UsernameInput {...defaultProps} onChange={onChange} />);
    const input = screen.getByLabelText("Enter your username");
    await userEvent.type(input, "a");
    expect(onChange).toHaveBeenCalled();
  });
});
