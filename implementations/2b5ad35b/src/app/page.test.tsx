import { render } from "@testing-library/react";
import Page from "./page";

test("renders a <main> element", () => {
  const { container } = render(<Page />);
  expect(container.querySelector("main")).toBeInTheDocument();
});

test("renders an empty <main> with no children", () => {
  const { container } = render(<Page />);
  const main = container.querySelector("main")!;
  expect(main.children).toHaveLength(0);
  expect(main.textContent).toBe("");
});

const brandingTerms = [
  "Get started",
  "Deploy",
  "Docs",
  "Learn",
  "Examples",
  "Vercel",
];

test.each(brandingTerms)(
  "does not contain Next.js branding text: %s",
  (term) => {
    const { container } = render(<Page />);
    expect(container.textContent).not.toContain(term);
  }
);
