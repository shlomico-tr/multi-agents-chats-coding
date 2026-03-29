# Build Record

## Bundle Size Report

**Date**: 2026-03-29
**Next.js Version**: 14.2.35
**Node Version**: v24.6.0

### Route: `/`

| Metric | Value | Threshold | Pass? |
|--------|-------|-----------|-------|
| First Load JS (gzipped) for `/` | 88.1 KB | < 150 KB | PASS |

### Build Chunk Breakdown

```
Route (app)                              Size     First Load JS
┌ ○ /                                    810 B          88.1 kB
└ ○ /_not-found                          872 B          88.1 kB
+ First Load JS shared by all            87.3 kB
  ├ chunks/117-a04b7b7b26d2337d.js       31.7 kB
  ├ chunks/fd9d1056-3eee857bde8f3b06.js  53.6 kB
  └ other shared chunks (total)          1.9 kB
```

### Console Error Audit

| Mode | Errors | Warnings |
|------|--------|----------|
| Development (`npm run dev`) | 0 | 0 |
| Production (`npm start`) | 0 | 0 |

### Dependency Audit

| Package | Used? | Location Confirmed By | Notes |
|---------|-------|-----------------------|-------|
| next | Yes | app/layout.tsx, app/page.tsx | Core framework |
| react | Yes | All component files | Core dependency |
| react-dom | Yes | Required by React/Next.js | Core dependency |
| @axe-core/playwright | Yes | e2e/accessibility.spec.ts | Accessibility testing |
| @playwright/test | Yes | e2e/*.spec.ts | E2E test framework |
| @swc/core | Yes | jest.config.ts (via @swc/jest) | Jest transform |
| @swc/jest | Yes | jest.config.ts | Jest SWC transformer |
| @testing-library/jest-dom | Yes | jest.setup.ts | Test matchers |
| @testing-library/react | Yes | __tests__/*.test.tsx | Component testing |
| @types/node | Yes | TypeScript type definitions | Standard TS tooling |
| @types/react | Yes | TypeScript type definitions | Standard TS tooling |
| @types/react-dom | Yes | TypeScript type definitions | Standard TS tooling |
| eslint | Yes | .eslintrc.json | Linting |
| eslint-config-next | Yes | .eslintrc.json | Next.js ESLint config |
| jest | Yes | jest.config.ts, package.json scripts | Test runner |
| jest-environment-jsdom | Yes | jest.config.ts (testEnvironment) | JSDOM test environment |
| serve | Yes | playwright.config.ts (webServer) | Static server for E2E tests |
| ts-node | Yes | Peer dep for jest.config.ts (TS) | Required by Jest for TS configs |
| typescript | Yes | tsconfig.json | TypeScript compiler |

### Verdict

- [x] First Load JS < 150 KB: PASS (88.1 KB)
- [x] Zero console errors in dev mode: PASS
- [x] Zero console errors in production mode: PASS
- [x] No unnecessary dependencies: PASS
