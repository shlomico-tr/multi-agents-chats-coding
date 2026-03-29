[
  {
    "phase_title": "Project Scaffold",
    "phase_order": 0,
    "tasks": [
      {
        "title": "Initialize Next.js 14 App Router project",
        "description": "Create the Next.js 14 project with package.json, tsconfig.json, next.config.js, app/layout.tsx, and app/page.tsx. The layout must set <html lang=\"en\"> and wrap children in <body>. The page must server-render an <h1>Hello World</h1> heading. Verify by running npm run dev and confirming the page loads with the heading visible."
      },
      {
        "title": "Create directory structure for components and lib",
        "description": "Create the components/ and lib/ directories at the project root. Add placeholder index files if needed to prevent import errors. Verify that TypeScript resolves imports from both directories without errors when referenced in app/page.tsx."
      },
      {
        "title": "Configure global CSS with body reset",
        "description": "Create app/globals.css with body { margin: 0; overflow: hidden } and any base reset styles. Import it in app/layout.tsx. Verify that the browser shows no default margins and the page does not scroll when content fits the viewport."
      }
    ]
  },
  {
    "phase_title": "Form Component",
    "phase_order": 1,
    "tasks": [
      {
        "title": "Create App client component with view state",
        "description": "Create components/App.tsx as a \"use client\" component that manages a view state (form vs circle) and a username string via useState. Render a placeholder div for the circle slot when view is 'circle', and the form slot when view is 'form'. Import and render <App /> in app/page.tsx below the h1. Verify the component mounts without errors."
      },
      {
        "title": "Build UsernameForm with validation and styling",
        "description": "Create components/UsernameForm.tsx and components/UsernameForm.module.css. The form contains a labeled text input and submit button. Submitting with an empty value displays an inline error message. Submitting with a valid username calls an onSubmit callback prop. Verify that empty submission shows the error and valid submission triggers the callback."
      },
      {
        "title": "Wire form submission to App view transitions",
        "description": "Connect UsernameForm's onSubmit to App so that a valid submission sets the username state and switches view to 'circle'. Add a reset mechanism (e.g., a button in circle view) that clears the username and returns to the form view. Verify the full round-trip: submit name → see circle placeholder → reset → see empty form."
      }
    ]
  },
  {
    "phase_title": "Circle and Animation",
    "phase_order": 2,
    "tasks": [
      {
        "title": "Implement truncateUsername utility",
        "description": "Create lib/truncate.ts exporting a pure function truncateUsername(name: string, maxLength?: number): string that returns the original string if within limit (default 20) or truncates to maxLength characters plus an ellipsis character. Verify with unit-level checks: a 21-char input returns 20 chars + '…', and a 15-char input is returned unchanged."
      },
      {
        "title": "Build BouncingCircle static render",
        "description": "Create components/BouncingCircle.tsx and components/BouncingCircle.module.css. Render a div with border-radius: 50%, minimum diameter of 120px, and the truncated username centered inside. Accept username as a prop and use truncateUsername. Verify the circle appears as a round element with text visible inside."
      },
      {
        "title": "Implement requestAnimationFrame bounce animation",
        "description": "Add a rAF animation loop inside BouncingCircle using useRef for animation state (x, y, dx, dy, diameter) and a ref to the circle DOM node. Update position via style.transform each frame. Reverse velocity on collision with all four viewport edges so the circle never exits the viewport. Cancel the rAF on component unmount via cleanup in useEffect. Verify the circle bounces continuously and stops cleanly on unmount."
      },
      {
        "title": "Add viewport resize handler for animation bounds",
        "description": "Add a resize event listener in BouncingCircle that updates the viewport width/height used by the animation loop. On resize, clamp the circle's current position so it stays within the new bounds. Remove the listener on unmount. Verify by resizing the browser window and confirming the circle remains visible and does not escape the viewport."
      }
    ]
  },
  {
    "phase_title": "Styling and Accessibility",
    "phase_order": 3,
    "tasks": [
      {
        "title": "Style the form view for responsive centering",
        "description": "Update UsernameForm.module.css so the form is visually centered on screen and readable from 320px to 1920px viewport widths. The error message must use a warning color (e.g., red or orange). Verify at 320px, 768px, and 1920px widths that the form is centered and the error text is clearly visible."
      },
      {
        "title": "Style the circle with contrast and centered text",
        "description": "Update BouncingCircle.module.css so the circle background and text colors achieve a contrast ratio of at least 4.5:1 per WCAG AA. Vertically and horizontally center the username text inside the circle using flexbox. Verify contrast with a contrast checker tool and visually confirm text centering."
      },
      {
        "title": "Implement responsive circle sizing",
        "description": "Update BouncingCircle so that on a 320px viewport the diameter is calculated as max(80, vw * 0.3) and scales appropriately on larger viewports. The diameter should be recalculated on resize. Verify at 320px width that the circle is approximately 96px and at larger widths it is at least 120px."
      },
      {
        "title": "Add ARIA attributes and keyboard navigation",
        "description": "Wire label htmlFor/id on the username input. Add aria-describedby and aria-invalid on the input when validation fails. Use role=\"alert\" on the error message element. Add an aria-live=\"polite\" region to announce view transitions between form and circle. Verify with Lighthouse Accessibility audit targeting a score of 90 or above."
      }
    ]
  },
  {
    "phase_title": "Quality and Verification",
    "phase_order": 4,
    "tasks": [
      {
        "title": "Manual acceptance criteria walkthrough",
        "description": "Manually verify all 10 acceptance criteria from the spec: h1 renders, form displays, validation works, circle appears with name, circle bounces, edges are respected, resize is handled, truncation works, form resets, and no XSS. Document pass/fail for each criterion. Report any failures for remediation."
      },
      {
        "title": "Run Lighthouse performance and accessibility audit",
        "description": "Run a Lighthouse audit on the production build (next build && next start). Verify LCP is at most 1.5 seconds, TTI is at most 2.0 seconds, and Accessibility score is 90 or above. Capture screenshots of the Lighthouse results. Report any metrics that fall below thresholds."
      },
      {
        "title": "Verify bundle size under threshold",
        "description": "Run next build and inspect the build output for total gzipped JavaScript size. Confirm the gzipped JS bundle is under 150 KB. Check the .next build output or use next-bundle-analyzer if needed. Report the exact bundle size and flag if it exceeds the limit."
      },
      {
        "title": "Verify animation frame rate performance",
        "description": "Open the app in Chrome DevTools Performance tab and record 10 seconds of the bouncing animation. Verify there are no sustained drops below 30 fps during the recording. Check for long tasks or layout thrashing. Report the average and minimum observed fps values."
      },
      {
        "title": "Verify XSS protection with script injection test",
        "description": "Enter <script>alert(1)</script> as the username in the form and submit. Verify the text renders as escaped visible text inside the circle, not as executable HTML. Inspect the DOM to confirm no script element was injected. Also test with other vectors like <img onerror> to confirm React's escaping is intact."
      }
    ]
  }
]