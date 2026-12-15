# Task 11N — browser-based GUI validation

## Scope

Automated browser QA is technical validation only. It is not the 10F five-person volunteer usability study, reviewer sign-off, or evidence of forecast readiness. Use synthetic fixtures and a local loopback server. Never use the personal live cache, collector store, private issuer artifacts, or real provider requests for browser QA.

The tracked `gui/qa.mjs` checks source observation freshness and source health, explicit cache/feed-age distinction, absence of document-level horizontal overflow, issue selection, history, system view, and browser console/page errors. It captures synthetic screenshots to a configurable temporary directory. It tests desktop (1600px), tablet (900px), and mobile (390px) widths. Current keyboard assertions verify visible Tab focus and Enter row selection; a comprehensive screen-reader audit and no-keyboard-trap audit are not claimed. Empty, stale snapshot, incomplete issue, and unavailable backend states are exercised through synthetic data/API responses.

## Current run record

- `node gui/qa.mjs` against the isolated synthetic walkthrough backend: **passed**, zero browser console/page errors.
- Desktop (1600px), tablet (900px), and mobile (390px) checked; document widths were 1600/1600, 900/900, and 390/390 respectively. The mobile issue table scrolls within its own table container (362px viewport / 381px table), not the document.
- Keyboard Tab focus was visible; focusing a row and pressing Enter selected it. The incomplete synthetic QIB remained an em dash rather than zero, and the unavailable model reason was visible.
- Separate synthetic states verified empty + stale snapshot (unknown source age shown) and unavailable feed. Source timestamp/cache-age distinction and coverage caveat were visible.
- Sanitized local screenshots are in `/tmp/opencode/task11n-screenshots/` (the prior exploratory run is in `/tmp/opencode/`). System detail/path fields are masked. These are local visual evidence only and are not for publication.
- `node --test gui/server/index.test.mjs`: **4 passed**; `npm run build`: passed (TypeScript + production Vite build).
- Chromium executable discovery now supports `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`, fixing the stale hardcoded 1243 path. Browser assertions remain deterministic and synthetic.

10F volunteer usability requirement remains separate and pending.

## Running safely

The tracked `gui/qa.mjs` expects a loopback server (default `http://127.0.0.1:8787/`) and an installed Chromium binary. Before running, start the GUI with an isolated temporary config and synthetic-only backend; verify the selected CLI fixture cannot invoke a provider. Then run:

```sh
PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH=/path/to/chrome \
IPO_GUI_QA_URL=http://127.0.0.1:8787/ \
IPO_GUI_QA_SCREENSHOT_DIR=/tmp/ipo-radar-browser-qa \
node gui/qa.mjs
```

The script must finish with zero browser errors and zero document overflow at 390px. Sanitize screenshots and inspect for personal paths/identifiers before retaining even privately. Never publish screenshots.
