# Product Specification — Hello World Next.js Username Circle App

## Overview and Goals

A single-page Next.js 14+ application (App Router, single `/` route) that lets a visitor enter a username, then displays it inside a circle that bounces continuously across the viewport. The scope is intentionally minimal: no backend, no auth, no persistence — just a clean demo of form handling and CSS animation in Next.js.

---

## Functional Requirements

| ID | Requirement |
|----|-------------|
| FR-1 | Landing page shows a "Username" labeled text input and a "Submit" button, with a "Hello World" heading above the form. |
| FR-2 | Valid submission (non-empty, non-whitespace) replaces the form with the circle display view within 200 ms. |
| FR-3 | Circle element is ≥ 120 px diameter (`border-radius: 50%`), has a distinct border/background color, and centers the username text inside it. |
| FR-4 | Circle animates continuously across the visible viewport, bouncing off all four edges and never going off-screen. |
| FR-5 | A "Reset" button on the circle view returns the user to the cleared form. |
| FR-6 | Submitting empty or whitespace-only input shows inline validation message "Please enter a username"; circle view is not shown. |
| FR-7 | Usernames longer than 20 characters are truncated with "…" inside the circle. |
| FR-8 | Username is rendered via React JSX (default escaping) — no raw HTML injection; XSS is prevented. |
| FR-9 | Page heading reads "Hello World". |
| FR-10 | Built with Next.js 14+ App Router; single route at `/`. |

---

## Non-Functional Requirements

| ID | Requirement | Threshold |
|----|-------------|-----------|
| NFR-1 | Largest Contentful Paint | ≤ 1.5 s (simulated fast 3G, Lighthouse) |
| NFR-2 | Time to Interactive | ≤ 2.0 s (simulated fast 3G) |
| NFR-3 | Animation frame rate | Sustained ≥ 30 fps on mid-range devices |
| NFR-4 | Initial JS bundle (gzipped) | < 150 KB |
| NFR-5 | Accessibility | All form controls have labels; Lighthouse Accessibility ≥ 90 |
| NFR-6 | Browser support | Latest 2 major versions of Chrome, Firefox, Safari, Edge |
| NFR-7 | Responsiveness | Correct layout from 320 px to 1920 px viewport width |

---

## User Stories

- **US-1 (Happy path):** As a visitor, I enter my username and see it in an animated bouncing circle, getting immediate visual feedback.
- **US-2 (Reset):** As a visitor, I click Reset to return to the form and try a different username without refreshing the page.
- **US-3 (Empty input):** As a visitor, I see a clear error message when I submit an empty field, so I know input is required.
- **US-4 (Long username):** As a visitor with a long username, my name is gracefully truncated so the layout stays intact.
- **US-5 (Mobile):** As a mobile visitor, the form and animation work on a small screen without horizontal scrolling.

---

## Acceptance Criteria

| AC | Maps to | Criterion |
|----|---------|-----------|
| AC-1 | FR-1 | Landing page renders a "Username" labeled input and a "Submit" button. |
| AC-2 | FR-2 | Valid submission hides the form and shows the circle view within 200 ms. |
| AC-3 | FR-3 | Circle renders with `border-radius: 50%`, minimum 120 px diameter, username visually centered. |
| AC-4 | FR-4 | Circle moves continuously and reverses on all viewport edges; never exits the visible area. |
| AC-5 | FR-5 | Clicking "Reset" returns to the form with the input field cleared. |
| AC-6 | FR-6 | Empty/whitespace submission shows "Please enter a username" inline; circle view is not shown. |
| AC-7 | FR-7 | A 21+ character username displays as first 20 chars + "…" inside the circle. |
| AC-8 | FR-8 | Submitting `<script>alert(1)</script>` renders as escaped text; no script executes. |
| AC-9 | FR-3, NFR-7 | On a 320 px viewport, the circle scales to remain fully visible with legible text. |
| AC-10 | NFR-3 | Chrome DevTools Performance shows no sustained drops below 30 fps over a 10-second animation sample. |

---

## Out of Scope

- Authentication, authorization, or session management
- Backend API or database (all state is client-side only)
- Deployment pipeline (CI/CD, Docker, hosting)
- Multi-page routing
- Internationalization (English only)
- Dark mode or theme switching
- Unit/integration test suite
- Analytics or telemetry
- Multiple simultaneous circles
- Persistent username history (no localStorage, cookies, or database)