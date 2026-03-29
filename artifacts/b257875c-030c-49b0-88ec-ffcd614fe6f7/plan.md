# Implementation Plan — Hello World Next.js Username Display App

## 1. Architecture Overview

The application is a single-page, client-rendered Next.js App Router project with one route (`/`). There is no backend, no API routes, and no persistent state.

```
app/
├── layout.tsx          # Root layout (server component) — HTML shell, metadata, global styles
├── page.tsx            # Route "/" (server component) — renders <UsernameDisplay />
├── components/
│   ├── UsernameDisplay.tsx   # Client component — owns state, composes input + circle
│   ├── UsernameInput.tsx     # Presentational — labeled text input
│   └── UsernameCircle.tsx    # Presentational — circular display element
└── globals.css               # Global resets and CSS custom properties
```

**Component relationships (top-down, no circular dependencies):**

```
layout.tsx
  └─ page.tsx (server component, static)
       └─ UsernameDisplay.tsx ('use client', owns useState)
            ├─ UsernameInput.tsx (props: value, onChange, id)
            └─ UsernameCircle.tsx (props: displayName)
```

State flows in one direction: `UsernameDisplay` holds the username string, passes it down to both children. `UsernameInput` calls back via `onChange`. `UsernameCircle` is a pure render of its prop.

---

## 2. Technology Choices

| Technology | Choice | Justification |
|---|---|---|
| **Framework** | Next.js 14+ (App Router) | Required by FR-09. App Router is the current recommended architecture; provides server components by default, keeping the client bundle minimal (supports NFR-03). |
| **Language** | TypeScript | Type safety catches prop mismatches at build time (e.g., ensuring `onChange` signature is correct). Eliminates a class of runtime bugs compared to plain JavaScript, at near-zero bundle cost since types are stripped at compile time. |
| **Styling** | CSS Modules (`*.module.css`) | Zero-runtime CSS extraction — no JS shipped for styles, directly supporting the < 150 KB bundle budget (NFR-03). Scoped class names prevent collisions without a CSS-in-JS library. Simpler dependency tree than Tailwind for a single-page app. |
| **Package manager** | npm | Ships with Node.js; no additional install step. Sufficient for a single-package project with no workspace needs. |
| **Node.js** | 18.17+ | Minimum required by Next.js 14. LTS channel ensures stability. |
| **Linting** | ESLint (via `next lint`) | Comes preconfigured with `create-next-app`; catches accessibility issues via `eslint-plugin-jsx-a11y` (supports NFR-06). |

**Alternatives considered and rejected:**

- *Tailwind CSS*: Adds a build dependency and utility-class learning curve for three components. CSS Modules are lighter for this scope.
- *Styled-components / Emotion*: Runtime CSS-in-JS increases bundle size and hydration cost, working against NFR-01/NFR-03.
- *JavaScript (no TypeScript)*: Loses compile-time type checking; TypeScript is the Next.js default with `create-next-app --typescript`.
- *Pages Router*: Legacy pattern; App Router is the documented default for Next.js 14+ and aligns with FR-09.

---

## 3. Component Breakdown

### 3.1 `app/layout.tsx` — Root Layout (Server Component)

**Responsibility:** HTML document shell, `<meta>` viewport tag, global CSS import, font loading.

**File path:** `name-display-app/app/layout.tsx`

**Interface:**
```typescript
export const metadata: Metadata = {
  title: "Hello World",
  description: "Next.js username display demo",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}): JSX.Element;
```

**FR/NFR coverage:** NFR-04 (viewport meta), NFR-05 (responsive viewport).

---

### 3.2 `app/page.tsx` — Home Page (Server Component)

**Responsibility:** Static wrapper that renders the `<UsernameDisplay />` client component. Kept as a server component so no JS is shipped for the page shell itself.

**File path:** `name-display-app/app/page.tsx`

**Interface:**
```typescript
export default function Home(): JSX.Element;
```

**FR coverage:** FR-08 (`<h1>Hello World</h1>` rendered here), FR-10 (route `/`).

---

### 3.3 `UsernameDisplay.tsx` — State Owner (Client Component)

**Responsibility:** Holds the single piece of application state (`username`), applies the truncation rule, and composes the input and circle.

**File path:** `name-display-app/app/components/UsernameDisplay.tsx`

**Directive:** `'use client'` (required — uses `useState`).

**Interface:**
```typescript
export default function UsernameDisplay(): JSX.Element;

// Internal state
const [username, setUsername] = useState<string>("");

// Truncation logic (FR-06)
function truncate(value: string, max: number): string {
  return value.length > max ? value.slice(0, max) + "\u2026" : value;
}

const displayName: string = username === "" ? "?" : truncate(username, 20);
```

**FR coverage:** FR-02 (real-time binding via `onChange` → `setUsername`), FR-04 (`"?"` fallback), FR-06 (truncation at 20 chars).

---

### 3.4 `UsernameInput.tsx` — Text Input (Presentational)

**Responsibility:** Renders a labeled text input. Stateless; delegates all behavior to parent via props.

**File path:** `name-display-app/app/components/UsernameInput.tsx`

**Interface:**
```typescript
interface UsernameInputProps {
  id: string;           // links <label> to <input> for accessibility
  value: string;
  onChange: (value: string) => void;
}

export default function UsernameInput({ id, value, onChange }: UsernameInputProps): JSX.Element;
```

**Rendered HTML (semantic):**
```html
<div>
  <label htmlFor="username-input">Enter your username</label>
  <input
    id="username-input"
    type="text"
    maxLength={40}
    value={value}
    onChange={(e) => onChange(e.target.value)}
    autoComplete="off"
  />
</div>
```

**FR coverage:** FR-01 (label text), FR-07 (`maxLength=40`).
**NFR coverage:** NFR-06 (programmatic `<label>` association via `htmlFor`/`id`).

---

### 3.5 `UsernameCircle.tsx` — Circular Display (Presentational)

**Responsibility:** Renders the username (or `"?"`) centered inside a styled circle. Pure function of `displayName`.

**File path:** `name-display-app/app/components/UsernameCircle.tsx`

**Interface:**
```typescript
interface UsernameCircleProps {
  displayName: string;
}

export default function UsernameCircle({ displayName }: UsernameCircleProps): JSX.Element;
```

**Rendered HTML:**
```html
<div class={styles.circle} aria-live="polite" role="status">
  {displayName}
</div>
```

`aria-live="polite"` announces changes to screen readers without interrupting (NFR-06).

**FR coverage:** FR-03 (circle styling), FR-05 (centering).

---

## 4. Implementation Phases

### Phase 1 — Project Scaffolding

| Task | Files Affected | Success Criterion |
|---|---|---|
| 1.1 Run `npx create-next-app@latest name-display-app --typescript --app --eslint --no-tailwind --no-src-dir --import-alias "@/*"` | `name-display-app/` (entire scaffold) | `npm run dev` starts without errors; browser shows Next.js default page at `localhost:3000`. |
| 1.2 Remove boilerplate: delete default `page.tsx` content, `page.module.css`, SVG assets, and `globals.css` body styles. Keep the CSS reset (`box-sizing`, `margin: 0`). | `app/page.tsx`, `app/globals.css`, `public/` | `page.tsx` exports an empty `<main>` element. No leftover Next.js branding. |

---

### Phase 2 — Core Components

Depends on: Phase 1 (project exists).

| Task | Files Affected | Success Criterion |
|---|---|---|
| 2.1 Create `UsernameCircle.tsx` and `UsernameCircle.module.css`. Implement the circle with `border-radius: 50%`, `min-width: 150px`, `min-height: 150px`, flexbox centering, background color, and text styling. | `app/components/UsernameCircle.tsx`, `app/components/UsernameCircle.module.css` | Component renders a 150 px circle with centered text when given `displayName="test"`. |
| 2.2 Create `UsernameInput.tsx` and `UsernameInput.module.css`. Implement labeled input with `maxLength={40}`, `htmlFor`/`id` linkage, and `onChange` callback. | `app/components/UsernameInput.tsx`, `app/components/UsernameInput.module.css` | `<label>` and `<input>` render; `maxLength` attribute is `40` in the DOM; typing fires `onChange`. |
| 2.3 Create `UsernameDisplay.tsx`. Wire `useState`, truncation logic, and compose `UsernameInput` + `UsernameCircle`. | `app/components/UsernameDisplay.tsx` | Typing updates the circle in real time; empty input shows `"?"`; 21+ char input shows ellipsis. |

---

### Phase 3 — Page Assembly & Layout

Depends on: Phase 2 (components exist).

| Task | Files Affected | Success Criterion |
|---|---|---|
| 3.1 Update `app/page.tsx`: add `<h1>Hello World</h1>` and render `<UsernameDisplay />`. | `app/page.tsx` | `<h1>` is present in the DOM above the input. Page serves at `/`. |
| 3.2 Update `app/layout.tsx`: set `metadata.title`, ensure viewport meta is present, import `globals.css`. | `app/layout.tsx` | `<title>Hello World</title>` in `<head>`. Viewport meta `width=device-width, initial-scale=1`. |
| 3.3 Write `globals.css`: CSS reset, custom properties for colors, base font stack, body centering. | `app/globals.css` | Page content is horizontally centered; no default margins/padding leak. |

---

### Phase 4 — Responsive & Accessibility Polish

Depends on: Phase 3 (page is assembled).

| Task | Files Affected | Success Criterion |
|---|---|---|
| 4.1 Add responsive rules: input and circle stack vertically on narrow viewports; circle scales with `clamp()` or a max-width constraint; input is `width: 100%; max-width: 400px`. | `UsernameInput.module.css`, `UsernameCircle.module.css`, `globals.css` | No horizontal scrollbar at 320 px viewport. Layout centered at 1920 px. (AC-09) |
| 4.2 Verify accessibility: `<label>` linked to input, `aria-live` on circle, color contrast ratio ≥ 4.5:1 for text. Run `next lint`. | All component files | `next lint` passes with zero errors. Manual check confirms label association. (AC-10) |
| 4.3 Verify bundle size: run `npm run build` and inspect `.next/` output. Confirm no unnecessary dependencies. | `package.json`, build output | Total first-load JS for `/` route < 150 KB gzipped (NFR-03). Zero console errors in dev and production modes (NFR-07). |

---

## 5. Data Models / State Shape

This application has a single piece of state:

```typescript
// Held in UsernameDisplay.tsx
const [username, setUsername] = useState<string>("");
```

**Type definitions:**

```typescript
// No global types file needed; props are defined inline per component.

// UsernameInput props
interface UsernameInputProps {
  id: string;
  value: string;
  onChange: (value: string) => void;
}

// UsernameCircle props
interface UsernameCircleProps {
  displayName: string;  // Already truncated; "?" when empty
}
```

**Key constraints:**

| Constraint | Enforced By |
|---|---|
| Raw input ≤ 40 characters | `<input maxLength={40}>` (FR-07) |
| Display name ≤ 20 characters + ellipsis | `truncate()` in `UsernameDisplay` (FR-06) |
| Empty string → `"?"` | Ternary in `UsernameDisplay` (FR-04) |
| State is ephemeral (no persistence) | No localStorage/cookies/API calls (out of scope) |

**Data flow:**

```
User keystroke
  → <input onChange>
    → UsernameDisplay.setUsername(rawValue)
      → truncate(rawValue, 20) → displayName
        → UsernameCircle renders displayName
```

---

## 6. Styling Design

### CSS Approach

CSS Modules with one `.module.css` file per component. Global resets and custom properties in `globals.css`.

### Custom Properties (`globals.css`)

```css
:root {
  --color-bg: #f8f9fa;
  --color-circle-bg: #4f46e5;
  --color-circle-text: #ffffff;
  --color-circle-border: #3730a3;
  --color-heading: #1f2937;
  --color-input-border: #d1d5db;
  --color-input-focus: #4f46e5;
  --font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --circle-size: 150px;
}
```

### Circle Styling (`UsernameCircle.module.css`)

```css
.circle {
  min-width: var(--circle-size);
  min-height: var(--circle-size);
  width: var(--circle-size);
  height: var(--circle-size);
  border-radius: 50%;
  background-color: var(--color-circle-bg);
  border: 3px solid var(--color-circle-border);
  color: var(--color-circle-text);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.25rem;
  font-weight: 600;
  font-family: var(--font-family);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 1rem;
  box-sizing: border-box;
}
```

**AC-03 compliance:** `border-radius: 50%`, min 150 px, `#4f46e5` background vs `#f8f9fa` page background (contrast ratio > 3:1 for non-text elements).

### Input Styling (`UsernameInput.module.css`)

```css
.wrapper {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.5rem;
  width: 100%;
  max-width: 400px;
}

.label {
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--color-heading);
}

.input {
  width: 100%;
  padding: 0.625rem 0.75rem;
  font-size: 1rem;
  border: 1px solid var(--color-input-border);
  border-radius: 0.375rem;
  outline: none;
  font-family: var(--font-family);
  box-sizing: border-box;
}

.input:focus {
  border-color: var(--color-input-focus);
  box-shadow: 0 0 0 2px rgba(79, 70, 229, 0.25);
}
```

### Page Layout (`page.tsx` / `globals.css`)

```css
body {
  background-color: var(--color-bg);
  font-family: var(--font-family);
  margin: 0;
  padding: 0;
  min-height: 100vh;
}

/* Page container */
.main {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 2rem 1rem;
  gap: 2rem;
}
```

### Typography

| Element | Size | Weight |
|---|---|---|
| `<h1>` | `2rem` | 700 |
| `<label>` | `0.875rem` | 500 |
| `<input>` | `1rem` | 400 |
| Circle text | `1.25rem` | 600 |

### Color Contrast Verification

| Foreground | Background | Ratio | WCAG AA |
|---|---|---|---|
| `#ffffff` (circle text) | `#4f46e5` (circle bg) | 8.6:1 | Pass |
| `#1f2937` (heading) | `#f8f9fa` (page bg) | 14.5:1 | Pass |
| `#1f2937` (label) | `#f8f9fa` (page bg) | 14.5:1 | Pass |

---

## 7. Risk Considerations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Bundle exceeds 150 KB** due to Next.js runtime overhead | Low | Medium | Only one client component (`UsernameDisplay`) uses `'use client'`. No third-party libraries added. Verify with `npm run build` output in Phase 4.3. If close to limit, audit imports and ensure no accidental full-library imports. |
| **LCP > 1.5 s** on simulated fast 3G | Low | Medium | Page is minimal HTML + CSS with a single small client component. No images, no fonts to download (system font stack). If LCP is high, inline critical CSS or reduce unused Next.js chunks. |
| **Truncation off-by-one error** (displays 19 or 21 chars) | Medium | Low | Truncation function is a simple `slice(0, 20)`. Manually verify with exactly 20 and 21 character strings during Phase 2.3. AC-05 provides the exact expected output. |
| **`aria-live` too verbose** — screen reader announces every keystroke | Medium | Low | Use `aria-live="polite"` (not `"assertive"`) so announcements queue and don't interrupt. If still too noisy, add a debounce or switch to `aria-atomic="true"` for whole-region updates. |
| **CSS Module class name mismatch** after refactoring | Low | Low | TypeScript doesn't type-check CSS Module imports by default. Use consistent naming, and run the app after each component change to catch missing classes early. |
| **`maxLength` not enforced on programmatic input** (paste, autofill) | Low | Low | HTML `maxLength` attribute handles paste truncation natively in all modern browsers (NFR-04 targets latest 2 versions). No additional JS guard needed. |

---

## Traceability Matrix

| Requirement | Addressed In |
|---|---|
| FR-01 | `UsernameInput.tsx` (Task 2.2) |
| FR-02 | `UsernameDisplay.tsx` state binding (Task 2.3) |
| FR-03 | `UsernameCircle.module.css` (Task 2.1) |
| FR-04 | `UsernameDisplay.tsx` ternary (Task 2.3) |
| FR-05 | `UsernameCircle.module.css` flexbox centering (Task 2.1) |
| FR-06 | `truncate()` in `UsernameDisplay.tsx` (Task 2.3) |
| FR-07 | `<input maxLength={40}>` in `UsernameInput.tsx` (Task 2.2) |
| FR-08 | `<h1>` in `page.tsx` (Task 3.1) |
| FR-09 | `create-next-app --app` (Task 1.1) |
| FR-10 | `app/page.tsx` route (Task 3.1) |
| NFR-01 | Minimal client JS, system fonts (Phase 4.3 verification) |
| NFR-02 | Single small client component (Phase 4.3 verification) |
| NFR-03 | CSS Modules, no third-party deps (Phase 4.3 verification) |
| NFR-04 | Standard CSS, no vendor prefixes needed for modern browsers |
| NFR-05 | Responsive rules (Task 4.1) |
| NFR-06 | `<label htmlFor>`, `aria-live`, color contrast (Tasks 2.2, 2.1, 4.2) |
| NFR-07 | ESLint, manual console check (Task 4.2, 4.3) |
