# TenantAid web

The tenant-facing frontend: React, Vite, Tailwind 4 and TypeScript. The spec is in `../docs/frontend/build-spec.md`.

```
npm install
npm run dev      # http://localhost:5173, /api is proxied to http://127.0.0.1:8000
npm run build    # type-check and build to dist/
```

For the API, run `make demo-api` from the repo root (no keys needed) or `make dev` (real model, needs `.env`).

- `src/index.css`: design tokens (`@theme`).
- `src/api.ts`: typed client for `docs/api.md`.
- `src/samples.ts`: sample photos (licences in `data/media/samples/CREDITS.md`).
- `src/components/ui.tsx`: early shared bits (Button, CopyButton, ErrorNote, Spinner, Field).
