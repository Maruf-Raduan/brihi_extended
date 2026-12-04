# brihi · ব্রীহি — web frontend

Farmer-first web app for the brihi rice advisory backend (`../backend`). Bangla by default, English toggle.

**Stack:** Next.js 16 (App Router) · React 19 · TypeScript · Tailwind 4 · shadcn/ui (new-york, Radix) · lucide · sonner. No axios — plain `fetch`.

## Run

```bash
# 1. backend (from ../backend): see its README. Allows http://localhost:3000 via CORS_ORIGINS.
# 2. frontend
cd web_frontend
cp .env.example .env.local      # set NEXT_PUBLIC_API_BASE_URL
npm install
npm run dev                     # http://localhost:3000
npm run build && npm start      # production
```

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Backend URL (default `http://localhost:8000`) |
| `NEXT_PUBLIC_SHOW_DEMO_LOGIN` | `1` shows a "demo farmer" button (dev only; needs `agri-db setup --demo`) |

## Single API point — `src/lib/api.ts`

All HTTP goes through one `request()`:

- `public_api_call(path, opts)` — no token (register, login, reference data, health).
- `private_api_call(path, opts)` — adds `Authorization: Bearer <jwt>`; a 401 clears the token and sends the user to `/login`.

Both give JSON in/out, a 60 s timeout and an `ApiError` (`status`, `detail`, `isNetwork`). Pages never call `fetch` directly; they use the typed functions in `src/lib/endpoints.ts`.

## Structure

```
src/app/            routes: / · (auth)/login,register · (app)/dashboard,lands,lands/[id],chat,reference,settings
src/components/ui/  shadcn components (hand-written, same API as the CLI output)
src/components/app/ shell, brand, charts, states, shared pieces
src/components/land|chat/  feature views (land tabs: overview, crops, irrigation, fertilizer, variety, history)
src/lib/            api, endpoints, types, auth, i18n (en/bn), theme, helpers
```

Theme tokens (green / lime / gold on cream, plus dark mode) live in `src/app/globals.css`.

## Notes

- Every number shown comes from the backend engines, with their sources and assumptions.
- Language and theme are stored on this device (`brihi.lang`, `brihi.theme`); the backend has no endpoint for saving language yet.
- API error `detail` strings are English.
- Chat needs a reachable Gemini key on the backend; otherwise the app shows a clear "not available" message.
