# DPR Sentinel — Frontend

React + TypeScript + Vite Appraisal Workbench for **NHAI DPR Sentinel** (`../dpr-sentinel-backend`).

## Quick start

```bash
npm install
npm run dev
```

The dev server runs on `http://localhost:5173` and proxies `/api/*` requests to `http://127.0.0.1:8000` (configurable via `VITE_API_BASE_URL`).

## Scripts

- `npm run dev` — start Vite development server
- `npm run build` — TypeScript check + production bundle
- `npm test` — run Vitest unit tests
