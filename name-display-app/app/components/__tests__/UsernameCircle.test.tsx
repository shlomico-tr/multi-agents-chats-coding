import { render, screen } from "@testing-library/react";
import UsernameCircle from "../UsernameCircle";

describe("UsernameCircle", () => {
  it("renders the displayName inside the circle", () => {
    render(<UsernameCircle displayName="Alice" />);
    expect(screen.getByText("Alice")).toBeInTheDocument();
  });

  it("has aria-live='polite' for screen reader announcements", () => {
    render(<UsernameCircle displayName="Bob" />);
    const element = screen.getByText("Bob");
    expect(element).toHaveAttribute("aria-live", "polite");
  });

  it("applies circle styling with correct classes", () => {
    const { container } = render(<UsernameCircle displayName="Test" />);
    const circle = container.firstChild as HTMLElement;
    expect(circle).toHaveClass("circle");
  });
});
