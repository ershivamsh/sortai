# SortAI — prototype

AI-assisted e-waste classification, colour-coded sorting, crate inventory and a
recycler bidding marketplace. Academic Design Thinking with AI project;
**prototype status**: working end-to-end demo with a mock classifier and
simulated payments.

## What works today

- FastAPI backend with health, auth (register/login/me), role gates and an
  admin-only account list.
- Full prototype database schema on SQLite, switchable to PostgreSQL via
  `DATABASE_URL`.
- Shared category taxonomy: 7 categories, crate colours, hazard levels,
  bilingual names, configurable pickup thresholds.
- Vision engine package with a stable `predict(image, mode)` interface, a
  deterministic **mock provider** (always labelled `source: mock`) and a
  class-specific confidence/hazard safety policy.
- Mobile-first web client: collector home, two-mode photo scan
  (component / whole device), hazardous-category acknowledgement, Needs Review
  queue, crate inventory with threshold progress, settings, recycler and admin
  dashboards, English and Hindi.
- Marketplace: publish threshold-reached crates, category-eligible recycler
  bids, accept a bid, handover weight, quality inspection and a clearly
  labelled simulated payment.
- Android debug APK wrapper in `mobile/` (built APK in `dist/`).
- Demo accounts, clearly flagged as fictional (`is_demo = true`).
- 46 automated tests, all passing.

The classifier is mock/manual only. There is no trained model, no accuracy
claim, no real recycler, and no real money transfer. See `docs/DEVLOG.md`.

## Quick start (Windows, from this folder)

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt

# run tests
.\.venv\Scripts\python -m pytest

# run the app (UI at /, API docs at /api/docs)
.\.venv\Scripts\python -m uvicorn backend.app:app --host 0.0.0.0 --port 8014
```

Copy `.env.example` to `.env` to change settings (never commit a real secret).

## Android APK (prototype)

The APK is a thin native WebView wrapper. It does not bundle the backend: the
phone and this computer must be on the same Wi-Fi, and the server must be
running on port 8014.

1. Install `dist/SortAI-debug.apk` on the phone (allow install from this file
   source when Android asks).
2. Start the server with the `--host 0.0.0.0 --port 8014` command above.
3. Allow inbound TCP 8014 in Windows Firewall (or accept the Windows prompt the
   first time Python listens).
4. Open SortAI. The default address is `http://10.21.135.127:8014/`. If that is
   not this computer's address, tap the small gear at the bottom right, enter
   the address shown by the server, and press Connect.

The APK is debug-signed, not a Play Store build. It is for the academic demo
only. The WebView file picker opens the Android image chooser; direct in-app
camera capture is not guaranteed. See `mobile/README.md` for build details.

## Demo accounts (fictional, seeded automatically)

| Username | Role | Password |
|---|---|---|
| `collector_demo` | Collector | `demo1234` |
| `shop_demo` | Shop owner | `demo1234` |
| `recycler_demo` | Recycler (verified **fictional**) | `demo1234` |
| `recycler_pending_demo` | Recycler (pending verification) | `demo1234` |
| `admin_demo` | Administrator | `demo1234` |

These are labelled demo accounts for the academic prototype. The "verified"
demo recycler is **not** a real CPCB-authorised recycler; that flag exists only
to exercise the marketplace UI.

## Layout

```
backend/          FastAPI app: api/, services/, models, schemas, security, seed, tests
vision_engine/    predict(image, mode) interface, safety policy, mock provider, tests
shared/           category taxonomy (single source of truth)
web/              mobile-first client
mobile/           Android WebView wrapper project
dist/             built debug APK
docs/             architecture, devlog
data/             SQLite DB + uploads (gitignored)
```

## Honesty rules baked into the code

- Every scan records its prediction source (`mock` / `heuristic` / `trained` /
  `manual`); failed inference raises an error, it is never faked.
- No accuracy numbers are claimed anywhere; the mock provider says so on every
  result.
- `payment_records.is_demo` is always true: payments are simulated, "no money
  transferred".
- Hazardous categories follow stricter confidence thresholds than ordinary
  ones; uncertain results route to Needs Review.
