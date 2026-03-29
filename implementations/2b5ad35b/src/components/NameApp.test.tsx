import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import NameApp from "./NameApp";

// AC-1: Input field is present and accepts text
test("renders a text input", () => {
  render(<NameApp />);
  expect(screen.getByRole("textbox")).toBeInTheDocument();
});

// AC-2: Submit button is present
test("renders a submit button", () => {
  render(<NameApp />);
  expect(screen.getByRole("button", { name: /submit/i })).toBeInTheDocument();
});

// AC-3: Initial state shows placeholder, not a name
test("shows placeholder text before any submission", () => {
  render(<NameApp />);
  expect(screen.getByText(/your name/i)).toBeInTheDocument();
  expect(screen.queryByTestId("name-display")).not.toBeInTheDocument();
});

// AC-4: Clicking Submit with a name displays name in the circle
test("displays submitted name in the circle on button click", async () => {
  render(<NameApp />);
  await userEvent.type(screen.getByRole("textbox"), "Alice");
  await userEvent.click(screen.getByRole("button", { name: /submit/i }));
  expect(screen.getByTestId("name-display")).toHaveTextContent("Alice");
});

// AC-5: Pressing Enter in the input displays the name
test("displays submitted name when Enter is pressed in the input", async () => {
  render(<NameApp />);
  await userEvent.type(screen.getByRole("textbox"), "Bob{enter}");
  expect(screen.getByTestId("name-display")).toHaveTextContent("Bob");
});

// AC-6: Empty submission shows an error message
test("shows error message on empty submission", async () => {
  render(<NameApp />);
  await userEvent.click(screen.getByRole("button", { name: /submit/i }));
  expect(screen.getByRole("alert")).toBeInTheDocument();
});

// AC-7: Whitespace-only input is treated as empty (trim validation)
test("treats whitespace-only input as empty and shows error", async () => {
  render(<NameApp />);
  await userEvent.type(screen.getByRole("textbox"), "   ");
  await userEvent.click(screen.getByRole("button", { name: /submit/i }));
  expect(screen.getByRole("alert")).toBeInTheDocument();
  expect(screen.queryByTestId("name-display")).not.toBeInTheDocument();
});

// AC-8: Circle element is at least 150x150px
// Asserts element.style (inline styles set in Phase 2 T4) — NOT getComputedStyle,
// which returns "" for CSS Module rules in jsdom.
test("circle container has minimum 150x150px dimensions via inline style", () => {
  render(<NameApp />);
  const circle = screen.getByTestId("name-circle") as HTMLElement;
  expect(parseInt(circle.style.width)).toBeGreaterThanOrEqual(150);
  expect(parseInt(circle.style.height)).toBeGreaterThanOrEqual(150);
});

// AC-9: Name text is centered inside the circle
// Asserts element.style (inline styles set in Phase 2 T4).
test("circle uses flex centering for name text via inline style", () => {
  render(<NameApp />);
  const circle = screen.getByTestId("name-circle") as HTMLElement;
  expect(circle.style.display).toBe("flex");
  expect(circle.style.alignItems).toBe("center");
  expect(circle.style.justifyContent).toBe("center");
});

// AC-10: After displaying a name, a new name can be submitted
test("allows re-entry: second submission replaces the first", async () => {
  render(<NameApp />);
  await userEvent.type(screen.getByRole("textbox"), "Alice");
  await userEvent.click(screen.getByRole("button", { name: /submit/i }));
  await userEvent.clear(screen.getByRole("textbox"));
  await userEvent.type(screen.getByRole("textbox"), "Bob");
  await userEvent.click(screen.getByRole("button", { name: /submit/i }));
  expect(screen.getByTestId("name-display")).toHaveTextContent("Bob");
});

// AC-11: Long names are capped at 50 characters by maxLength
test("input enforces maxLength of 50 characters", () => {
  render(<NameApp />);
  const input = screen.getByRole("textbox") as HTMLInputElement;
  expect(input.maxLength).toBe(50);
});

// AC-12: Input has an accessible label
test("input has an accessible label", () => {
  render(<NameApp />);
  expect(screen.getByLabelText(/name/i)).toBeInTheDocument();
});

// AC-13: No error shown in initial state
test("no error message shown before any interaction", () => {
  render(<NameApp />);
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});
