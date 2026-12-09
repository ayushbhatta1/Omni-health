# Omni Health Lab frontend

React, TypeScript and Vite, styled with plain CSS. See the repository README for the API, clinical limitations and privacy notes.

```bash
npm ci
npm run dev             # http://localhost:5173
npm run typecheck       # tsc for the app and the Vite config
npm run check:contrast  # fails if any colour pair is below WCAG AA (4.5:1 text, 3:1 UI)
npm run build           # production build in dist/
npm run preview         # serves dist/ on http://localhost:4173
```

Set `VITE_API_URL` in `.env.local` to point at another API (default `http://localhost:8000`). `VITE_` values are public in the bundle, so never put secrets in them.

```
src/
  components/   Navigation, result view, shared status states
  pages/        Home, Analysis (lazy)
  services/     api.ts, the only code that calls the API
  hooks/        useOnline, usePageHeading
  styles/       tokens.css (colours, both themes) and app.css
  theme.ts      light/dark theme, saved in localStorage
scripts/
  check-contrast.mjs
qa/
  smoke.py      Playwright mobile smoke check against a stubbed API
```
