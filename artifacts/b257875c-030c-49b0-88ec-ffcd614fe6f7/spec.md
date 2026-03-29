# Hello World Next.js Username Display App — Product Specification

## 1. Overview and Goals

This project delivers a single-page Next.js web application that prompts the user for a username and displays it prominently inside a circular element on screen. The purpose is to provide a minimal, visually appealing "hello world" experience that demonstrates basic user input handling and dynamic rendering in Next.js.

**Goals:**

- Provide a text input where a visitor can type a username.
- Display the entered username inside a styled circle in real time.
- Deliver a clean, centered, responsive layout that works across modern browsers and devices.
- Keep the codebase minimal and easy to understand as a starter/demo project.

## 2. Functional Requirements

| ID    | Requirement |
|-------|-------------|
| FR-01 | The app displays a single text input field labeled "Enter your username" on the main page. |
| FR-02 | As the user types into the input field, the entered text is rendered inside a circular display element on the same page, updating on every keystroke (real-time binding). |
| FR-03 | The circular display element is a visible circle (minimum 150 px diameter) with a distinct border or background color that distinguishes it from the page background. |
| FR-04 | When the input field is empty, the circle displays the placeholder text "?" to indicate that no username has been entered yet. |
| FR-05 | The username text inside the circle is horizontally and vertically centered. |
| FR-06 | If the entered username exceeds 20 characters, only the first 20 characters followed by an ellipsis ("…") are shown inside the circle. |
| FR-07 | The input field has a maximum length attribute of 40 characters to prevent excessively long input. |
| FR-08 | The page has a heading that reads "Hello World" displayed above the input and circle. |
| FR-09 | The app is built with Next.js (version 14 or later) using the App Router. |
| FR-10 | The entire experience lives on a single route (`/`). |

## 3. Non-Functional Requirements

| ID     | Requirement | Threshold |
|--------|-------------|-----------|
| NFR-01 | **Initial page load (Largest Contentful Paint)** | Less than or equal to 1.5 seconds on a simulated fast 3G connection (Lighthouse). |
| NFR-02 | **Time to Interactive** | Less than or equal to 2.0 seconds on the same simulated connection. |
| NFR-03 | **Bundle size** | Total transferred JavaScript below 150 KB gzipped for the initial route. |
| NFR-04 | **Browser support** | Must render and function correctly on the latest two major versions of Chrome, Firefox, Safari, and Edge. |
| NFR-05 | **Responsiveness** | Layout remains usable and visually correct at viewport widths from 320 px to 1920 px. |
| NFR-06 | **Accessibility** | The input field has an associated `<label>` element; the page achieves a Lighthouse Accessibility score of 90 or above. |
| NFR-07 | **No runtime errors** | The browser console shows zero errors or unhandled warnings during normal usage (type a name, clear the field, re-type). |

## 4. User Stories

### US-01 — Happy path: entering a username

> As a **visitor**, I want to type my username into an input field and immediately see it displayed inside a circle on the page, so that I can confirm my username looks correct.

### US-02 — Empty state

> As a **visitor**, I want to see a placeholder ("?") inside the circle when I have not entered anything yet, so that I understand where my username will appear.

### US-03 — Long username handling

> As a **visitor** with a long username (e.g., "alexanderhamilton1776"), I want the circle to display a truncated version with an ellipsis rather than overflowing or breaking the layout, so that the page remains visually clean.

### US-04 — Mobile usage

> As a **mobile visitor**, I want the input field and circle to be comfortably sized and properly stacked on a narrow screen, so that I can use the app without horizontal scrolling.

### US-05 — Clearing the input

> As a **visitor**, I want to clear the input field and see the circle revert to the "?" placeholder immediately, so that the display always reflects the current state of my input.

## 5. Acceptance Criteria

| Criterion | Linked FR | Pass Condition |
|-----------|-----------|----------------|
| AC-01 | FR-01 | A text input with the label "Enter your username" is visible on page load without scrolling. |
| AC-02 | FR-02 | Typing "alice" into the input causes the circle to display "alice" within 100 ms of the last keystroke. |
| AC-03 | FR-03 | The circular element has `border-radius: 50%`, a minimum width and height of 150 px, and a background or border color different from the page background. |
| AC-04 | FR-04, FR-05 | On initial load (empty input), the circle shows "?" centered both horizontally and vertically. |
| AC-05 | FR-06 | Entering "abcdefghijklmnopqrstuvwxyz" displays "abcdefghijklmnopqrst…" (first 20 characters plus ellipsis) inside the circle. |
| AC-06 | FR-07 | The input field prevents typing beyond 40 characters (verified via DOM `maxLength` attribute). |
| AC-07 | FR-08 | An `<h1>` element containing the text "Hello World" is present above the input field. |
| AC-08 | FR-09, FR-10 | The project uses Next.js App Router with the page component located at `app/page.tsx` (or `.jsx`), and the app serves content at the `/` route. |
| AC-09 | NFR-05 | At 320 px viewport width, the input and circle are fully visible without horizontal scrolling, and at 1920 px width, the layout is centered and not stretched edge-to-edge. |
| AC-10 | NFR-06 | The `<input>` element has a programmatically associated `<label>`. Lighthouse Accessibility score is 90 or above. |

## 6. Out of Scope

- **Backend or API routes** — no server-side data processing, databases, or API endpoints.
- **Authentication or authorization** — no login, signup, or session management.
- **Persistent storage** — the username is not saved to any database, local storage, or cookies.
- **Multi-page navigation** — the app is a single route; no additional pages or routing.
- **Form submission** — there is no submit button or form POST; display updates in real time.
- **Deployment configuration** — CI/CD pipelines, Docker images, or hosting setup are not included.
- **Internationalization (i18n)** — the app is English-only.
- **Dark mode or theme switching** — a single visual theme is sufficient.
- **Unit or integration tests** — testing infrastructure is not required for this initial scope.
