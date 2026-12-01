# SortAI — architecture (prototype)

## Stack decisions and why

| Decision | Choice | Reversible alternative |
|---|---|---|
| Backend | FastAPI (Python 3.11) | — |
| ORM / persistence | SQLAlchemy 2 + **SQLite** now | `DATABASE_URL=postgresql://…` swaps with no code change; must be re-verified before any production use |
| Client | Mobile-first web app, vanilla ES modules, no build step, served by the same FastAPI process | Native Flutter/Android wrap is future work; the collector UI stays phone-shaped and browser-testable today |
| Auth | PBKDF2 password hashing (stdlib) + HMAC-signed bearer tokens; roles enforced server-side | Production would add proper secret management and rate limiting |
| Inference | Local package `vision_engine`; deterministic **mock provider** now | Heuristic (OpenCV) and trained (TFLite/ONNX) providers plug into the same `predict()` interface |
| Migrations | `create_all` on startup (reproducible prototype) | Alembic once schema stabilises |

Rationale: one command starts the whole demo on any laptop; the harness (and a
university evaluator) can exercise every screen in a browser; no Node build
chain or Android SDK is required for the core chain.

## Structure

```
backend/
  app.py            create_app(): init_db → seed → routers → static web/
  config.py         pydantic-settings (env/.env)
  database.py       engine, SessionLocal, get_db, init_db
  models.py         18-table schema (full prototype domain)
  schemas.py        pydantic request/response models
  security.py       pbkdf2 hashing, HMAC tokens
  seed.py           idempotent demo seed (labelled fictional)
  api/              deps (auth/roles) + routes_auth, routes_meta, routes_admin
  services/         business logic per phase (scans, inventory, marketplace…)
  tests/            pytest, isolated SQLite file, seeded demo users
vision_engine/
  interface.py      Prediction dataclass, InferenceError/InvalidImage
  safety.py         class-specific thresholds → propose / needs_review / hazard_warning
  providers/mock.py deterministic synthetic provider (source="mock")
  tests/            provider + policy tests
shared/taxonomy.py  7 categories, crate colours, hazard levels, thresholds, hi/en names
web/                Phase 2: mobile-first client
```

## Data model (summary)

users (+collector/recycler profiles) · material_categories (copied from
taxonomy, admin-editable later) · crates · scans (+classification_results,
hazard_alerts) · crate_items (one per confirmed scan, unique scan_id) ·
inventory_transactions (append-only audit) · material_lots · pickup_requests ·
bids · pickups · purity_inspections · payment_records (is_demo=true) ·
user_corrections (counted_for_training=false until curated) · audit_events.

Key integrity rules encoded in the schema:
- `crate_items.scan_id` UNIQUE → a confirmed scan becomes exactly one item.
- `crate_items.lot_id` → inventory reservation links items to a published lot.
- `pickups.lot_id`/`bid_id` UNIQUE → one pickup per accepted bid, never two.
- `payment_records.reference` UNIQUE, `is_demo` default True.

## Safety and honesty policy

- Hazardous categories require ≥0.85 confidence to be proposed (caution 0.80,
  ordinary 0.75). Defaults to tune with validation data, not validated claims.
- `damaged_battery` flag → high-priority warning, always needs review.
- `unknown`/unsupported label → always Needs Review; never auto-categorised.
- Whole-device mode never routes an item into a crate; it hands over whole.
- The inference source is stored with every scan and shown in the UI.
- No accuracy, latency or safety-certification claims anywhere.

## Testing

`pytest` covers: health, category catalogue, schema integrity, auth (login,
register, role gates, duplicate/conflict), token rejection, mock provider
(determinism, invalid image rejection, both modes) and every safety-policy
branch including the damaged-battery and low-confidence-battery rules.

## Roadmap

Phases 2–7 follow the project plan: app shell → scan flow → inventory/threshold
engine → marketplace/pickups/payments → model evaluation → final validation.
Progress and results are recorded in `docs/DEVLOG.md`.
