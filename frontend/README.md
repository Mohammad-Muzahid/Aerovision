# frontend

`dashboard/` — the operations dashboard: React 19, TypeScript, Vite, Material UI.

```text
dashboard/src/
  api/          typed API client and response types
  config/       navigation (all 13 sections) and the simulated terminal layout
  theme/        design tokens and the MUI theme
  layout/       app shell: sidebar and top bar
  components/   reusable UI: KPI card, panel, status pill, terminal map, …
  hooks/        polling and the shared system-status context
  pages/        one component per section
  test/         Vitest + Testing Library
```

Run with `make frontend` (http://localhost:5173); the dev server forwards `/api`, `/health` and `/ready` to the API.
The dashboard shows only live data: a value a later phase delivers is shown as "—" with that phase.
