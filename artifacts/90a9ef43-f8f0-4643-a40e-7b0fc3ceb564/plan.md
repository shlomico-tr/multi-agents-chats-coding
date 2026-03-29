# Implementation Plan — Hello World Next.js Username Circle App

## 1. Architecture Overview

The application is a single-page, client-only Next.js 14+ App Router project. The server component shell (`app/page.tsx`) delivers the `<h1>` and client boundary; all interactive logic lives in `"use client"` components.

```
User Input → React State → View Toggle → Animation Loop
     ↑                                         │
     └──── Reset Action ←──────────────────────┘
```

No data leaves the browser. No API, no database, no server-side logic. Top-level state lives in React `useState`; animation state lives entirely in `useRef` to avoid 60 re-renders per second.

---

## 2. Technology Choices

| Choice | Why |
|--------|-----|
| **Next.js 14+ App Router** | FR-10 mandates it. Server component shell enables SSR of `<h1>` for fast LCP (NFR-1). Current standard over legacy Pages Router. |
| **TypeScript** | Catches prop/callback mismatches at compile time (e.g., `AnimationState` shape). Zero runtime cost; included in `create-next-app`. |
| **CSS Modules** | Zero JS runtime cost (vs. styled-components/Emotion adds 5–15 KB). Built into Next.js. Simple enough scope that Tailwind's verbosity would be overkill. |
| **`requestAnimationFrame`** | CSS `@keyframes` cannot dynamically reverse direction on edge collision. rAF provides frame-by-frame control with precise boundary checks. Position applied via `transform: translate()` for GPU compositing. |
| **`useRef` for animation state** | Keeps `x`, `y`, `dx`, `dy` out of React state — avoids 60 re-renders/second. Writes directly to `element.style.transform`. |

---

## 3. Component Breakdown

| Component | File | Responsibility |
|-----------|------|----------------|
| Root layout | `app/layout.tsx` | `<html lang="en">`, `<body>`, metadata. Server component. |
| Page shell | `app/page.tsx` | Server-renders `<h1>Hello World</h1>`; imports `<App />`. SSR of heading drives LCP. |
| `App` | `components/App.tsx` | `"use client"` root. Owns `view: 'form' \| 'circle'` and `username: string`. Routes `handleSubmit` / `handleReset` callbacks. |
| `UsernameForm` | `components/UsernameForm.tsx` | Controlled input with validation. Reports via `onSubmit(username: string)`. Never owns the submitted value. |
| `BouncingCircle` | `components/BouncingCircle.tsx` | Renders circle, owns animation state via refs, runs rAF loop, handles resize. |
| `truncateUsername` | `lib/truncate.ts` | Pure utility: `name.slice(0, 20) + '…'` if over limit. |

**Key props interfaces:**

```typescript
interface UsernameFormProps {
  onSubmit: (username: string) => void;
}

interface BouncingCircleProps {
  username: string;
  onReset: () => void;
}
```

---

## 4. Implementation Phases

### Phase 1 — Project Scaffold
| Task | Files | Success Criterion |
|------|-------|-------------------|
| 1.1 Init Next.js 14 project | `package.json`, `tsconfig.json`, `next.config.js`, `app/layout.tsx`, `app/page.tsx` | `npm run dev` serves page with "Hello World" heading |
| 1.2 Create directory structure | `components/`, `lib/` | Directories exist, no import errors |
| 1.3 Configure global CSS | `app/globals.css` | `body { margin: 0; overflow: hidden }` applied |

### Phase 2 — Form Component
| Task | Files | Success Criterion |
|------|-------|-------------------|
| 2.1 Create `App.tsx` | `components/App.tsx` | Manages view state; renders placeholder circle slot |
| 2.2 Build `UsernameForm.tsx` | `UsernameForm.tsx`, `UsernameForm.module.css` | Label wired; empty submit shows error; valid submit calls callback |
| 2.3 Wire form to App state | `components/App.tsx` | Submit → circle view; Reset → cleared form |

### Phase 3 — Circle & Animation
| Task | Files | Success Criterion |
|------|-------|-------------------|
| 3.1 `truncateUsername` utility | `lib/truncate.ts` | 21-char name returns 20 chars + `…` |
| 3.2 `BouncingCircle` static render | `BouncingCircle.tsx`, `.module.css` | ≥ 120 px diameter, `border-radius: 50%`, truncated text |
| 3.3 rAF bounce animation | `BouncingCircle.tsx` | Bounces all four edges; never exits viewport; cancels on unmount |
| 3.4 Viewport resize handler | `BouncingCircle.tsx` | Resize clamps position to new bounds; no escape |

### Phase 4 — Styling & Accessibility
| Task | Files | Success Criterion |
|------|-------|-------------------|
| 4.1 Style form view | `UsernameForm.module.css` | Centered, readable 320–1920 px; error in warning color |
| 4.2 Style circle view | `BouncingCircle.module.css` | Contrast ratio ≥ 4.5:1; text vertically centered |
| 4.3 Responsive circle sizing | `BouncingCircle.tsx` | 320 px viewport: `diameter = max(80, vw * 0.3)` |
| 4.4 ARIA & keyboard nav | Both form + circle components | Labels wired; `aria-live` for view transitions; Lighthouse A11y ≥ 90 |

### Phase 5 — Quality & Verification
| Task | Success Criterion |
|------|-------------------|
| 5.1 Manual AC walkthrough | All 10 ACs checked off |
| 5.2 Lighthouse audit | LCP ≤ 1.5 s, TTI ≤ 2.0 s, Accessibility ≥ 90 |
| 5.3 Bundle size check | `next build` gzipped JS < 150 KB |
| 5.4 FPS verification | DevTools Performance: no sustained drops below 30 fps |
| 5.5 XSS verification | `<script>alert(1)</script>` renders as escaped text |

---

## 5. Data Models / State Schema

```typescript
// App.tsx — React useState
type View = 'form' | 'circle';
interface AppState {
  view: View;
  username: string;  // empty string when in form view
}

// UsernameForm.tsx — React useState
interface FormState {
  inputValue: string;
  error: string | null;
}

// BouncingCircle.tsx — useRef (never triggers re-render)
interface AnimationState {
  x: number;        // px from left
  y: number;        // px from top
  dx: number;       // horizontal velocity (px/frame)
  dy: number;       // vertical velocity (px/frame)
  diameter: number; // ≥ 120 px standard; responsive on small viewports
}
```

### State Transitions

**form → circle (FR-2):**  
`UsernameForm.onSubmit(name)` → `App` sets `username = name`, `view = 'circle'` → `BouncingCircle` mounts, `useEffect` starts rAF loop.

**circle → form (FR-5):**  
Reset click → `App` sets `view = 'form'`, `username = ''` → `BouncingCircle` unmounts (`useEffect` cleanup cancels rAF) → `UsernameForm` mounts with empty input.

---

## 6. Animation Design

### Core Loop

```typescript
function animate() {
  const state = animationRef.current;
  const vw = window.innerWidth;
  const vh = window.innerHeight;

  state.x += state.dx;
  state.y += state.dy;

  // Right / left boundary
  if (state.x + state.diameter > vw) { state.x = vw - state.diameter; state.dx = -Math.abs(state.dx); }
  if (state.x < 0)                   { state.x = 0;                   state.dx =  Math.abs(state.dx); }

  // Bottom / top boundary
  if (state.y + state.diameter > vh) { state.y = vh - state.diameter; state.dy = -Math.abs(state.dy); }
  if (state.y < 0)                   { state.y = 0;                   state.dy =  Math.abs(state.dy); }

  if (circleRef.current)
    circleRef.current.style.transform = `translate(${state.x}px, ${state.y}px)`;

  rafIdRef.current = requestAnimationFrame(animate);
}
```

`Math.abs` on reversal prevents the "stuck in corner" bug from repeated sign flips.

### Resize Handler

```typescript
const handleResize = () => {
  const s = animationRef.current;
  s.x = Math.max(0, Math.min(s.x, window.innerWidth  - s.diameter));
  s.y = Math.max(0, Math.min(s.y, window.innerHeight - s.diameter));
};
window.addEventListener('resize', handleResize);
```

### Responsive Diameter (AC-9)

```typescript
const diameter = window.innerWidth < 400 ? Math.max(80, window.innerWidth * 0.3) : 120;
// 320 px viewport → diameter = max(80, 96) = 96 px
```

### Cleanup

```typescript
return () => {
  cancelAnimationFrame(rafIdRef.current);
  window.removeEventListener('resize', handleResize);
};
```

---

## 7. Security Considerations

- **XSS (FR-8):** React JSX escapes all string interpolation by default. `{displayName}` inside the circle `<div>` is safe. Never use `dangerouslySetInnerHTML`, `innerHTML`, or `eval` with user input.
- **Minimal attack surface:** No backend, no API, no cookies, no localStorage, no URL parameters consumed. All state is ephemeral client-side.
- **Recommended CSP (production):**
  ```
  Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'
  ```

---

## 8. Accessibility Plan

```jsx
// Label wiring
<label htmlFor="username-input">Username</label>
<input id="username-input" aria-describedby={error ? "username-error" : undefined} aria-invalid={!!error} />
{error && <p id="username-error" role="alert">{error}</p>}

// View transition announcement
<div aria-live="polite" className="sr-only">
  {view === 'circle' ? `Showing bouncing circle for ${username}` : 'Username form'}
</div>
```

- **Keyboard nav:** `<form onSubmit>` + `<button type="submit">` — Enter submits natively. Standard Tab order; no traps.
- **Color contrast:** Circle background `#4A90D9` + white text → ratio ~4.6:1 (WCAG AA). Fall back to `#3A7BC8` (~5.2:1) if needed.
- **Target:** Lighthouse Accessibility ≥ 90 (NFR-5).

---

## 9. Risk Considerations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| **Animation jank on low-end devices** | Medium | Medium | Use only `transform: translate()` (GPU-composited). No layout reads inside rAF loop. Loop is ~10 arithmetic ops/frame. |
| **Circle escaping viewport on resize** | Medium | Low | `resize` handler synchronously clamps position. Per-frame boundary check catches any overshoot within one frame. |
| **Bundle size exceeds 150 KB (NFR-4)** | Low | High | Next.js runtime ~85 KB + React ~40 KB = ~125 KB gzipped. App code < 5 KB. Verified in Phase 5 task 5.3. No third-party deps beyond the framework. |
| **LCP regression from client-rendered heading** | Low | High | `<h1>Hello World</h1>` is server-rendered in `page.tsx` — present in initial HTML before any JS executes. Confirmed via Lighthouse in Phase 5. |