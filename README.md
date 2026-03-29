# Hello World Site

A minimal, single-file static "Hello, World!" web page.

## HTML Validation

This project validates `index.html` against the [W3C Nu HTML Checker](https://validator.w3.org/nu/) to ensure standards-compliant HTML5 with zero errors.

### How it works

The Playwright test at `e2e/w3c-validation.spec.ts` reads `index.html` from disk, POSTs its contents to the W3C Nu HTML Checker online API (`https://validator.w3.org/nu/?out=json`), and asserts that the response contains zero messages with `type === "error"`.

### Running the validation

```bash
npx playwright test e2e/w3c-validation.spec.ts
```

Or as part of the full test suite:

```bash
npx playwright test
```

### Prerequisites

- Node.js with `fetch` support (v18+)
- Internet access (the test calls the W3C online API)
- Playwright browsers installed (`npx playwright install`)
