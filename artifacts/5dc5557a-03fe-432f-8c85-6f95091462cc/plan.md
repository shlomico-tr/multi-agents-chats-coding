# Implementation Plan — Hello World Site

**Status:** READY FOR REVIEW | **Date:** 2026-03-29
**Spec Reference:** `artifacts/5dc5557a-03fe-432f-8c85-6f95091462cc/spec.md`

---

## 1. Architecture Overview

A single static HTML file (`index.html`) — no server, no build pipeline, no runtime dependencies. One component with embedded CSS in a `<style>` block. Opens directly via `file://` or any static file server.

```
┌─────────────────────────────────┐
│         index.html              │
│                                 │
│  ┌───────────┐  ┌────────────┐  │
│  │  <head>   │  │  <body>    │  │
│  │  - meta   │  │  - <h1>    │  │
│  │  - title  │  │  "Hello,   │  │
│  │  - style  │  │   World!"  │  │
│  └───────────┘  └────────────┘  │
└─────────────────────────────────┘
         │
         ▼
    Browser renders (no JS)
```

---

## 2. Technology Choices

| Choice | Selected | Justification |
|--------|----------|---------------|
| Markup | HTML5 | Required by FR-02; the only standard for web page structure |
| Styling | Embedded `<style>` block | FR-07/AC-07 mandate a single file; `<style>` keeps CSS readable vs inline `style` attributes |
| Layout | CSS Flexbox on `<body>` | Simplest centering solution (`justify-content: center; align-items: center; min-height: 100vh`); CSS Grid adds no benefit for one element |
| Font | System font stack (`-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`) | Satisfies AC-06 (non-default font) without external files (FR-07) |
| Viewport | `<meta name="viewport" content="width=device-width, initial-scale=1">` | Required by FR-04/AC-04; prevents 980 px default layout on mobile |
| JavaScript | None | FR-08/NFR-07 require full render without JS; zero `<script>` tags also eliminates XSS surface |
| Build tooling | None | Explicitly out of scope; ≤ 5 KB constraint (NFR-02/AC-08) is trivially met without minification |
| Testing | Playwright + axe-core + W3C Nu Checker + `wc -c` | Multi-browser support (NFR-04), accessibility audit (AC-09), HTML validation (AC-12), size check (AC-08) |

---

## 3. Component Breakdown

### 3.1 HTML Document (`index.html`)

| Section | Responsibility | Traces To |
|---------|---------------|-----------|
| `<!DOCTYPE html>` | Triggers standards mode | FR-02, AC-02 |
| `<html lang="en">` | Root element with language attribute | NFR-03, AC-09 |
| `<meta charset="UTF-8">` | Character encoding declaration | FR-04, AC-04 |
| `<meta name="viewport" ...>` | Responsive viewport configuration | FR-04, AC-04, NFR-05, AC-11 |
| `<title>` | Non-empty page title | FR-03, AC-03 |
| `<style>` | All CSS (layout, typography, color) | FR-05, FR-06, AC-05–07 |
| `<h1>Hello, World!</h1>` | Sole visible content element | FR-01, AC-01 |

### 3.2 CSS Rules (within `<style>`)

| Rule | Responsibility | Traces To |
|------|---------------|-----------|
| Universal reset (`* { margin: 0; padding: 0; box-sizing: border-box; }`) | Eliminates default margins that cause scrollbars | NFR-05, AC-11 |
| `body` flex centering | Centers `<h1>` in viewport | FR-05, AC-05 |
| `h1` typography | Styled appearance with accessible contrast | FR-06, AC-06, NFR-03, AC-09 |

### 3.3 Test Harness (development only, not shipped)

| Component | Responsibility |
|-----------|---------------|
| Playwright test suite | Browser assertions for AC-01–07, AC-10–11 |
| `@axe-core/playwright` | Accessibility audit for AC-09 |
| Shell `wc -c` check | File size verification for AC-08 |
| W3C Nu HTML Checker | Validation for AC-12 |

---

## 4. Implementation Phases

### Phase 1: Create the HTML File

| Task | Description | Success Criterion | Traces To |
|------|-------------|-------------------|-----------|
| **T1.1** | Create `index.html` skeleton with DOCTYPE, `<html lang="en">`, `<head>`, `<body>` | Valid HTML5 structure; all three elements present | FR-02, AC-02 |
| **T1.2** | Add charset and viewport `<meta>` tags to `<head>` | Both meta tags present in DOM | FR-04, AC-04 |
| **T1.3** | Add `<title>Hello, World!</title>` | `document.title` is non-empty | FR-03, AC-03 |
| **T1.4** | Add `<h1>Hello, World!</h1>` as sole `<body>` child | Exactly one `<h1>` with text `"Hello, World!"` | FR-01, AC-01 |
| **T1.5** | Add `<style>` block with universal reset, body flex centering, `h1` typography (system font stack, `2.5rem`, `700`, color `#1a1a2e`) | `<h1>` centered within ±10% of viewport; font-size ≥ 16 px; non-default font applied | FR-05–06, AC-05–06 |
| **T1.6** | Verify zero `<link>`, `<script>`, `<img>`, or external URL references | `grep -cE '<link\|<script\|<img\|url\(' index.html` returns 0 | FR-07–08, AC-07, NFR-07 |
| **T1.7** | Verify file size ≤ 5120 bytes via `wc -c index.html` | Byte count ≤ 5120 | NFR-02, AC-08 |

### Phase 2: Accessibility & Contrast Audit

| Task | Description | Success Criterion | Traces To |
|------|-------------|-------------------|-----------|
| **T2.1** | Calculate contrast ratio for `h1` color (`#1a1a2e`) on body background; adjust if < 4.5:1 | Ratio ≥ 4.5:1 (`#1a1a2e` on `#ffffff` ≈ 16.0:1) | NFR-03, AC-09 |
| **T2.2** | Confirm `<html lang="en">` is present | `lang` attribute on `<html>` | NFR-03, AC-09 |

### Phase 3: Cross-Browser & Responsive Verification

| Task | Description | Success Criterion | Traces To |
|------|-------------|-------------------|-----------|
| **T3.1** | Open in latest Chrome, Firefox, Safari, Edge | No rendering anomalies | NFR-04, AC-10 |
| **T3.2** | Set viewport to 320 px; confirm no horizontal scrollbar | `scrollWidth ≤ clientWidth` | NFR-05, AC-11 |
| **T3.3** | Disable JS; confirm identical render | Visual inspection passes | NFR-07, FR-08 |

### Phase 4: Automated Test Suite (CI Readiness)

| Task | Description | Success Criterion | Traces To |
|------|-------------|-------------------|-----------|
| **T4.1** | Playwright assertions: single `<h1>`, exact text, DOCTYPE, `<title>`, meta tags, no external resources, centering, font-size, non-default font | All assertions pass | AC-01–07 |
| **T4.2** | axe-core accessibility test | 0 violations | AC-09 |
| **T4.3** | Shell `wc -c` file size check | Exit 0 when ≤ 5120 bytes | AC-08 |
| **T4.4** | W3C Nu HTML Checker validation step | 0 errors | AC-12 |
| **T4.5** | 320 px viewport and multi-browser matrix (chromium, firefox, webkit) | Pass in all three engines | AC-10, AC-11 |
| **T4.6** | Viewport centering assertion: `<h1>` bounding rect center vs viewport center, delta ≤ 10% | Passes in all browsers | AC-05 |

---

## 5. Data Model

No application data. The document structure is the schema:

```
Document
├── DOCTYPE: html
└── html (lang="en")
    ├── head
    │   ├── meta (charset="UTF-8")
    │   ├── meta (name="viewport", content="width=device-width, initial-scale=1")
    │   ├── title: "Hello, World!"
    │   └── style: (embedded CSS)
    └── body
        └── h1: "Hello, World!"
```

**Invariants:** Exactly one `<h1>`. Zero `<script>`, `<link rel="stylesheet">`, or `<img>` elements. Total bytes ≤ 5120.

---

## 6. API Design

No API. Programmatic surfaces that exist are testing/validation interfaces only:

| Surface | Consumer | Protocol |
|---------|----------|----------|
| `index.html` (file path) | Browser, test runner, CI | `file://` or HTTP via static server |
| Playwright | CI pipeline | Node.js process, local HTTP server |
| W3C Nu Checker | CI pipeline | `java -jar vnu.jar index.html` or HTTP POST |
| `wc -c` | CI pipeline | Shell command |

---

## 7. Risk Considerations

| # | Risk | Likelihood | Impact | Mitigation |
|---|------|-----------|--------|------------|
| **R1** | Color contrast fails WCAG AA (AC-09) | Medium | High | Pre-calculate ratio in T2.1. `#1a1a2e` on `#ffffff` ≈ 16.0:1 — well above 4.5:1. Re-verify if background changes. |
| **R2** | Horizontal scroll at 320 px (AC-11) | Medium | Medium | Universal reset in T1.5 eliminates default margins. `rem`-sized `<h1>` wraps naturally. Verified in T3.2. |
| **R3** | W3C validation errors (AC-12) | Low | Medium | Run Nu Checker during development (T4.4). Avoid XHTML-style self-closing tags; ensure `lang` is present. |
| **R4** | FCP > 0.5 s on fast 3G (NFR-01) | Low | Low | At ≤ 5 KB, file transfers in one TCP round-trip on fast 3G (~350 ms total). No action needed beyond the size constraint. |
| **R5** | Centering assertion flaky in CI (AC-05) | Low | Medium | Use ±10% tolerance. Calculate `(rect.left + rect.width / 2)` vs `viewportWidth / 2`. Fall back to headed mode if flakiness occurs. |

---

## 8. Security Considerations

| Concern | Status | Notes |
|---------|--------|-------|
| No inline event handlers | ✅ Satisfied | Zero `on*` attributes, no `javascript:` URIs, no `<script>` tags — eliminates XSS surface |
| No external resource loading | ✅ Satisfied | AC-07 mandates zero external refs; also eliminates SSRF and CDN supply-chain risk |
| Content-Security-Policy | ⚠️ N/A for `file://` | No practical benefit for this file served locally. If later served via HTTP, add CSP at the server level. |
| No sensitive data | ✅ Satisfied | File contains only "Hello, World!", CSS, and HTML boilerplate |

---

## 9. Traceability Matrix

| Requirement | Tasks |
|-------------|-------|
| FR-01 / AC-01 | T1.4, T4.1 |
| FR-02 / AC-02 | T1.1, T4.1 |
| FR-03 / AC-03 | T1.3, T4.1 |
| FR-04 / AC-04 | T1.2, T4.1 |
| FR-05 / AC-05 | T1.5, T4.1, T4.6 |
| FR-06 / AC-06 | T1.5, T4.1 |
| FR-07 / AC-07 | T1.6, T4.1 |
| FR-08 | T1.6, T3.3 |
| NFR-01 | T1.7 (size constraint), R4 analysis |
| NFR-02 / AC-08 | T1.7, T4.3 |
| NFR-03 / AC-09 | T2.1, T2.2, T4.2 |
| NFR-04 / AC-10 | T3.1, T4.5 |
| NFR-05 / AC-11 | T1.5, T3.2, T4.5 |
| NFR-06 / AC-12 | T4.4 |
| NFR-07 | T1.6, T3.3 |

---

## 10. Quality Gate Checklist

- [x] Every FR and NFR traces to at least one task
- [x] Every AC traces to a validation task
- [x] All technology choices justified with rationale
- [x] Phases ordered by dependency (1 → 2 → 3 → 4)
- [x] Each task is concrete and assignable
- [x] All risks have mitigation strategies
- [x] No circular component dependencies (single component)
- [x] AC-05 centering addressed with ±10% tolerance in T4.6
- [x] NFR-01 FCP satisfied by ≤ 5 KB file size (R4)
- [x] NFR-07/FR-08 no-JS render satisfied by zero `<script>` tags, verified T1.6 + T3.3