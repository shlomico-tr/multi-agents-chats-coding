# Product Specification — Hello World Next.js Username Circle App

## Overview and Goals

A single-page Next.js application that prompts the user for a username via a form input, then displays the submitted username enclosed in a circle that animates across the screen. The goal is a minimal, visually engaging "hello world" demo of form handling and CSS animation in Next.js.

**Key objectives:**

- Provide a clean input form for username entry.
- Render the submitted username inside a visible circular element.
- Animate the circle (with the username inside) so it continuously moves around the screen.
- Keep the scope minimal — no backend, no auth, no persistence.

---

## Functional Requirements

| ID   | Requirement |
|------|-------------|
| FR-1 | The app displays a single text input field labeled "Username" and a "Submit" button on the landing page. |
| FR-2 | When the user types a username and clicks Submit (or presses Enter), the form is replaced by the circle display view. |
| FR-3 | The circle display view shows the submitted username centered inside a circular element (minimum 120 px diameter, `border-radius: 50%` or SVG equivalent, distinct border or background color). |
| FR-4 | The circular element continuously animates across the visible viewport, bouncing off edges so it remains fully on-screen at all times. |
| FR-5 | A "Reset" button is visible on the circle display view. Clicking it returns the user to the input form with the field cleared. |
| FR-6 | If the user submits an empty or whitespace-only username, the app shows an inline validation message ("Please enter a username") and does not navigate to the circle view. |
| FR-7 | Usernames longer than 20 characters are truncated with an ellipsis ("…") inside the circle to prevent overflow. |
| FR-8 | The app sanitizes the displayed username to prevent XSS — no raw HTML is rendered (React's default JSX escaping is sufficient). |
| FR-9 | Page heading reads "Hello World" above the input form. |
| FR-10 | Built with Next.js 14+ using the App Router; single route at `/`. |

---

## Non-Functional Requirements

| ID    | Requirement | Threshold |
|-------|-------------|-----------|
| NFR-1 | Largest Contentful Paint | ≤ 1.5 s on simulated fast 3G (Lighthouse) |
| NFR-2 | Time to Interactive | ≤ 2.0 s on simulated fast 3G |
| NFR-3 | Animation frame rate | Sustained ≥ 30 fps during circle movement on mid-range devices |
| NFR-4 | Initial JS bundle (gzipped) | < 150 KB |
| NFR-5 | Accessibility | All form controls have associated labels; Lighthouse Accessibility score ≥ 90 |
| NFR-6 | Browser support | Latest 2 major versions of Chrome, Firefox, Safari, Edge |
| NFR-7 | Responsiveness | Layout renders correctly on viewports from 320 px to 1920 px wide |

---

## User Stories

**US-1 — Happy path:** As a visitor, I want to enter my username and see it displayed inside an animated circle bouncing around the screen, so that I get immediate visual feedback of my input.

**US-2 — Reset:** As a visitor, I want to click a Reset button to go back and enter a different username, so that I can try again without refreshing the page.

**US-3 — Empty input (error path):** As a visitor, I want to see a clear error message when I submit an empty username, so that I know I need to provide a value before the animation can appear.

**US-4 — Long username:** As a visitor with a long username, I want the display to gracefully truncate my name inside the circle, so that the layout does not break.

**US-5 — Mobile usage:** As a mobile visitor, I want the input form and circle animation to work properly on a small screen without horizontal scrolling.

---

## Acceptance Criteria

| AC ID | Maps to | Criterion |
|-------|---------|-----------|
| AC-1  | FR-1    | The landing page renders a text input with a visible "Username" label and a "Submit" button. |
| AC-2  | FR-2    | Clicking Submit with a valid username (non-empty, non-whitespace) hides the form and displays the circle view within 200 ms. |
| AC-3  | FR-3    | The circle element has `border-radius: 50%` (or SVG equivalent) with a minimum rendered diameter of 120 px, and the username text is visually centered inside it. |
| AC-4  | FR-4    | The circle moves continuously across the viewport and reverses direction upon hitting any viewport edge; it never disappears off-screen. |
| AC-5  | FR-5    | Clicking "Reset" returns the user to the form view with the input field empty. |
| AC-6  | FR-6    | Submitting an empty or whitespace-only value displays the message "Please enter a username" adjacent to the input, and the circle view is not shown. |
| AC-7  | FR-7    | A username of 21+ characters is displayed as the first 20 characters followed by "…" inside the circle. |
| AC-8  | FR-8    | Entering `<script>alert(1)</script>` as a username renders it as visible escaped text inside the circle; no script executes. |
| AC-9  | FR-3, NFR-7 | On a 320 px-wide viewport, the circle scales down if needed so that it and its text remain fully visible within the viewport bounds. |
| AC-10 | NFR-3   | During the circle animation, Chrome DevTools Performance tab shows no sustained frame drops below 30 fps over a 10-second sample. |

---

## Out of Scope

- **Authentication / authorization** — no login, signup, or session management.
- **Backend API or database** — all state is client-side only; no server persistence.
- **Deployment pipeline** — no CI/CD, Docker, or hosting configuration.
- **Multi-page routing** — single-page experience, single route at `/`.
- **Internationalization (i18n)** — English only.
- **Dark mode / theme switching** — a single visual theme is sufficient.
- **Unit or integration test suite** — tests are recommended but not a deliverable of this spec.
- **Analytics or telemetry** — no tracking scripts or event logging.
- **Multiple simultaneous circles** — only one username and one circle at a time.
- **Persistent username history** — previously entered usernames are not stored or recalled (no localStorage, cookies, or database).
