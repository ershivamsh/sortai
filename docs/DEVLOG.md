# SortAI — development log

Honest phase-by-phase record: what was implemented, what was actually run and
what passed, known limitations, next task.

## Phase 0 — repository audit (2026-11-17)

- Repository was **empty**; no framework, dependencies or prior code to
  preserve. Proposed stack documented in `docs/ARCHITECTURE.md`.
- Defaults chosen (reversible): FastAPI + SQLAlchemy (SQLite now, PostgreSQL
  via `DATABASE_URL`), mobile-first web client served by the same process,
  mock inference provider behind a stable interface.

## Phase 1 — architecture and foundations (2026-11-17)

**Implemented**
- Shared taxonomy: 7 categories with crate colours/numbers, hazard levels,
  bilingual (en/hi) names and guidance, per-category pickup thresholds.
- Vision engine: `Prediction` contract, `predict(image, mode)` entry point,
  safety policy (class-specific thresholds; damaged-battery and unknown routes)
  and a deterministic mock provider labelled `source="mock"`.
- Backend: config via env, SQLAlchemy schema covering the full prototype
  domain (18 tables), PBKDF2+HMAC auth, role-gated routes (auth, meta, admin),
  idempotent demo seed, health endpoint.
- Tests: 26 (backend API + vision engine).

**Commands executed**
- `python -m venv .venv` · `pip install -r requirements.txt` (into venv)
- `python -m pytest` → **26 passed** in 1.58s (1 benign starlette/httpx
  deprecation warning)
- Live boot: `uvicorn backend.app:app --port 8014` → `GET /api/health` → 200
  `{"status":"ok","database":"ok","prediction_provider":"mock"}`

**Files created** — `.gitignore`, `requirements.txt`, `pytest.ini`,
`.env.example`, `README.md`, `shared/taxonomy.py`,
`vision_engine/{__init__,interface,safety}.py`,
`vision_engine/providers/mock.py`, `backend/{config,database,models,schemas,
security,seed,app}.py`, `backend/api/{deps,routes_auth,routes_meta,
routes_admin}.py`, 5 test modules, `docs/`.

**Issues fixed during the phase**
- Admin-user test asserted all users were demo; corrected to check demo-flagged
  accounts only (self-registered test users legitimately have `is_demo=false`).
- Teardown could not delete the SQLite file on Windows; engine is now disposed
  before unlink.
- Removed a leftover language-validation expression in register route.

**Known limitations / not implemented yet**
- No UI yet (Phase 2); API only.
- Mock inference only; no trained model, no accuracy claims.
- No rate limiting; secret default is a labelled insecure dev value.
- Migrations are `create_all`, not Alembic.

**Next task (Phase 2)** — working application shell: demo login/role screen,
collector and recycler dashboards wired to the real API, Hallmark app-screen
design system, seeded demo views.

## Phase 2 — working app shell and role dashboards (2026-11-20)

**Implemented**
- Backend scan service: image upload (size/type validated), SHA-256 duplicate
  detection (one photo per collector per 24 h, regardless of scan mode),
  inference through the `vision_engine` interface, safety-policy decisions,
  confirm-into-crate with optional weight + weight source, review, reject,
  manual correction with audit events, and hazard acknowledgement enforced
  server-side (a hazardous category cannot be confirmed without it).
- Role-scoped APIs: collector summary/crates/review queue; recycler summary
  with handled categories and verification state; admin overview, user list
  and review queue; language preference `PATCH /api/auth/me`.
- Crate aggregates per category: item count, summed weight, threshold,
  progress and `threshold_reached`, plus counts of unweighed items.
- Client (vanilla ES modules, no build step): hash router with role tabs,
  demo login and self-registration, collector home, two-mode scan flow
  (component / whole device), safety-gated result screen, hazardous-category
  acknowledgement, manual-category escape hatch behind a disclosure, review
  and discard paths, crate inventory with threshold progress and review list,
  settings (language, voice, account, runtime), recycler dashboard, admin
  overview.
- Bilingual EN/HI UI with server-persisted preference; colour-coded crates
  always paired with icon, text and optional spoken guidance (Web Speech API,
  labelled optional when the device has no voice).
- Hallmark app-screen design system (scope `app`, genre modern-minimal, theme
  Dose): tokens, base and app stylesheets; mobile-first layouts.

**Files created or substantially extended**
- `backend/services/scans.py`, `backend/api/routes_scans.py`,
  `backend/api/routes_collector.py`, `routes_recycler.py`, `routes_admin.py`,
  `backend/app.py` (routers, no-store asset middleware),
  `backend/tests/test_scans.py`, `backend/tests/test_web.py`.
- `web/index.html`, `web/css/{tokens,base,app}.css`,
  `web/js/{main,api,icons,i18n,dom,voice}.js`,
  `web/js/views/{auth,home,scan,crates,settings,recycler,admin}.js`,
  `data/demo/` probe images.

**Commands executed**
- `.\.venv\Scripts\python -m pytest` → **43 passed** (1 benign
  starlette/httpx deprecation warning).
- `node --check` on every client module → all parse.
- `.\.venv\Scripts\python -m uvicorn backend.app:app --port 8014` → live.
- `sloplint` static and rendered (Edge via `CHROME_PATH`): **0 FAIL,
  0 REFLEX, 1 finish WARN** (gate F4: four filled button recipes).
- Live walkthrough: collector demo login; component scan → low-confidence
  battery → openness of manual correction → confirm to Crate 4 with weight;
  whole-device scan → review-only, no crate form, send for review; review
  queue open and reopen; confident battery (89%) → acknowledgement guard
  blocks confirmation until ticked → Crate 2 with weight; crates page
  aggregates; language switch to Hindi (persisted as `hi` on the server and
  in `PATCH`); recycler dashboard; admin overview; role tab labels.

**Issues fixed during the phase**
- Served modules were cached by the browser and ran stale copy; added a
  `Cache-Control: no-store` middleware for `/`, HTML, `/js/` and `/css/`.
- Recycler/admin tabs rendered raw keys (`nav.recycler`, `nav.overview`);
  added explicit tab-label keys.
- "1 hazard alerts" pluralisation; added a singular string and branch.
- Progress bars animated `width` (gate 10a); now animate
  `transform: scaleX(var(--fill))` with a reduced-motion opt-out.
- Em dash in the document title (gate 19) and raw `2px` margins (gate 24a)
  replaced with a colon and `--space-3xs`.
- Demo-account rows were 64 px tall and tripped the rendered control-height
  check; reduced to a 48 px minimum.
- Whole-device predictions carry `label_key` like `device_phone` with no
  category; the result screen never offers a crate form for them.
- Duplicate uploads return `409` with `detail.scan_id`; the UI offers
  "Open earlier result" instead of silently re-scanning.

**Known limitations / not implemented yet**
- Inference is the deterministic mock provider only; no trained model and no
  accuracy claims. Every result says so in the UI.
- Marketplace, bidding, pickup verification and payments are **not** built
  yet; the recycler dashboard says so explicitly.
- Admin/centre review is read-only from the client; approvals and verification
  actions arrive later.
- No offline scan queue: offline shows a banner, and new scans need a
  connection.
- No rate limiting; bearer token in `localStorage` (prototype only).
- Hindi copy is translated but not professionally reviewed.
- Voice depends on installed browser voices; there is no recorded audio
  fallback.

**Next task (Phase 3)** — recycler marketplace: publish threshold-reached
crates as material lots, category-eligible bids, pickup verification, and
simulated payments labelled "Demo Payment — No Money Transferred".

## Phase 3 — marketplace, pickups and demo payments (2026-11-23)

**Implemented**
- Marketplace service (`backend/services/marketplace.py`):
  - Publish only crates whose measured weight reaches the category threshold;
    items are reserved so they leave the available crate totals.
  - One open lot per category per collector; cancel releases the items.
  - Verified recyclers only, and only for categories in
    `categories_handled`; one active bid per recycler per lot (resubmitting
    updates it); bids expire after 72 h.
  - Accept exactly one bid: the lot leaves the market, other bids are
    rejected, and a pickup is scheduled.
  - Pickup lifecycle `scheduled -> collected -> quality_verified -> completed`.
  - Quality inspection records purity, contamination notes and an adjustment
    factor, and recomputes the final amount from the actual handover weight.
  - Payment requires a completed inspection and is always recorded with
    `is_demo=True`, `method="demo_transfer"`, a `DEMO-` reference and the
    label "Demo Payment: No Money Transferred". No UPI, bank or card data is
    accepted anywhere.
- Role-scoped API: collector market/publish/cancel/accept/collected; recycler
  market/bid/withdraw/verify/pay. Cross-role calls return 403.
- Client marketplace view for both roles: publishable crate cards with
  threshold progress, lot cards with bid tables and accept actions, pickup
  panels, inspection forms and clearly labelled demo-payment panels. Added a
  `Market` tab for collectors, shop owners and recyclers, plus links from the
  home and crates screens. Bilingual EN/HI copy and tinted cards paired with
  category icons.
- Tests: `backend/tests/test_marketplace.py` covers threshold refusal, publish
  and reservation, duplicate publish, unverified and wrong-category bids, bid
  edit, accept, handover, blocked early payment, quality adjustment,
  completion, admin totals, role gates and cancel/release.

**Commands executed**
- `.\.venv\Scripts\python -m pytest -q` → **46 passed** (1 benign
  starlette/httpx deprecation warning).
- `node --check` on all 14 client modules (copied to `.mjs` for the check) →
  all parse.
- `sloplint` rendered (Edge via `CHROME_PATH`): **0 FAIL, 0 REFLEX,
  1 finish WARN** (gate F4, pre-existing four filled button recipes).
- Live walkthrough at `http://127.0.0.1:8014/`:
  - Seeded one 5.2 kg copper item for `collector_demo`, then published
    `LOT-2026-0001` from the Market tab.
  - `recycler_demo` bid ₹140/kg (₹728 estimate); collector accepted; recycler
    name and scheduled pickup appeared.
  - Collector recorded a 5.0 kg handover; recycler saved a 92% purity check
    with a 0.9 adjustment (₹630 final).
  - Recycler recorded the demo payment; pickup became `Completed` with
    reference `DEMO-00001-864E71`.
  - Switched to Hindi: market headings, bid table and pickup labels rendered
    fully translated; no raw i18n keys; browser console showed no errors.

**Issues fixed during the phase**
- Missing market i18n keys (`pickup_date`, `submitted`, `bids_count`,
  `recycler`, `scheduled`, `code`) initially rendered as raw keys; added EN
  and HI strings.
- Marketplace CSS was absent, so lot and payment panels were unstyled; added
  `.market-grid`, `.market-list`, `.market-lot`, `.bid-form`, `.payment-box`
  and responsive rules.
- Sloplint gate 67 rejected an uppercase tracked lot code; changed it to a
  plain small label. Gate 3 rejected the 4 px side stripe; replaced it with a
  tinted inset ring.
- Added a dedicated `market` icon so the new tab is not a question mark.

**Known limitations / not implemented yet**
- Marketplace prices, bids, recyclers and payments are demo records. No real
  recycler is integrated, no money moves and no certificate is issued.
- Bid expiry is evaluated on read; there is no background job that notifies
  anyone when a bid expires.
- No notifications, chat, dispute flow or transport scheduling.
- Admin cannot yet approve recyclers from the client; demo verification comes
  from the seed.
- The client has no offline queue; marketplace actions need a connection.
- Hindi copy is translated but not professionally reviewed.

**Next task (Phase 4)** — package the prototype as an installable Android
debug APK (native WebView wrapper around the LAN-served app), with explicit
setup notes about Wi-Fi, the server process and the demo-payment limits.

## Phase 4 — Android debug APK wrapper (2026-11-23)

**Implemented**
- `mobile/` native Android project, package `ai.sortai.prototype`
  (minSdk 24, targetSdk 36), no AndroidX or third-party runtime dependencies.
- Single `MainActivity` hosting a WebView with JavaScript, DOM storage,
  content-URI access and a system image chooser for `<input type="file">`.
- Default server `http://10.21.135.127:8014/`, persisted in
  SharedPreferences; a small gear button and the load-failure dialog both
  open a server-address editor that accepts a bare IP, host:port or full URL.
- Hardware/gesture Back walks WebView history first. Cleartext HTTP is allowed
  for the local demo. A native "Starting SortAI" frame is drawn before the
  WebView is constructed so cold starts do not look frozen.
- Vector launcher icon, Material light theme, app label "SortAI".
- Edge-to-edge handling for Android 15+: root view padding from system-bar
  and display-cutout insets, with dark status/navigation bar icons so the web
  header is not hidden.

**Commands executed**
- `gradle assembleDebug` → **BUILD SUCCESSFUL**, 33 tasks.
  APK: `mobile/app/build/outputs/apk/debug/app-debug.apk` (854,500 bytes),
  copied to `dist/SortAI-debug.apk`
  (SHA-256 `EC0D6B95F09392D298E25CD9FD4F2E68F8703D3FB0609458DE15716AEA636EBA`).
- `apksigner verify` → signature valid (Android debug certificate).
- `aapt dump badging` → package `ai.sortai.prototype`, versionName
  `0.1.0-debug`, minSdk 24, targetSdk 36, permissions INTERNET and
  ACCESS_NETWORK_STATE, launchable activity `.MainActivity`.
- `node --check` → all 14 web modules parse; live server health 200.

**Verification status (honest)**
- The APK was **not** verified installed on a physical phone.
- An Android 17 emulator (4 GB AVD on a 15.7 GB host with about 1.4 GB free)
  was attempted twice. Android's own `system_server` repeatedly died
  (`DeadSystemException`) and package/activity services became unavailable
  (`Failure calling service package: Broken pipe`). The APK itself installed
  once and the activity appeared in the resolver table, but the emulator never
  reached a stable screen, so no UI claim is made.
- The WebView UI itself is the same client already exercised in the desktop
  browser (Phase 3 walkthrough), but that is not the same as a phone test.
- OneDrive repeatedly locked `mobile/app/build/intermediates/.../values` with
  `AccessDeniedException` after the first successful build. The final APK was
  built from a temp copy of `mobile/` outside OneDrive, then copied back.

**Known limitations / not implemented yet**
- Debug-signed, not a Play Store release; no release signing key.
- The wrapper needs the FastAPI server running and reachable on port 8014.
- Windows Firewall inbound access for the venv Python could not be added from
  a non-elevated shell. If the phone cannot connect, an administrator must
  allow TCP 8014.
- Camera capture uses the system image picker, not an in-app camera preview.
- Web Speech may be unavailable inside the WebView, so voice guidance can be
  missing on some devices.
- If the PC's hotspot-assigned IP changes, the address must be updated with
  the gear button.

**Next task (Phase 5)** — install on the physical phone on the same Wi-Fi,
allow TCP 8014, confirm login and photo upload, then record any device-specific
WebView issues (file chooser, voice, back navigation) before the final demo.
