# Migration notes: local (SQLite) -> company hosting (Firestore + IAP)

Everything below is a single switch: set `APP_ENV=hosted`. The Firestore and IAP code is written but **has not been run against real Google services**; test it in a staging project first.

## 1. Database: `FirestoreAppRepository`
| What | Where |
|---|---|
| Interface all code uses | `backend/app/repository.py` (`AppRepository`) |
| Local implementation | `backend/app/sqlite_repo.py` |
| Firestore implementation | `backend/app/firestore_repo.py` |
| Chosen by `APP_ENV` | `make_repository()` in `backend/app/main.py` |

- Install `requirements-hosted.txt` (`google-cloud-firestore`, `google-auth`, `requests`).
- Set `GOOGLE_CLOUD_PROJECT` and `FIRESTORE_DATABASE` (blank = `(default)`) in the environment.
- Collections = `requests, materials, site_maps, markers, history, settings`, one document per record, document ID = the record's stable ID (`SCF-0001`, `MAT-00001`, ...). Counters live in `_counters`, flags in `_meta`.
- Optimistic concurrency (`version`) is enforced in a Firestore transaction in `update_record`.
- `list_records` reads whole collections and filtering is done in Python (`services.filter_requests`). That is fine for thousands of rows; add Firestore queries/indexes if it grows much larger.
- Soft-deleted records keep `deleted: true`; nothing is physically removed (except "Clear demo data").

## 2. Identity: Google IAP
- `backend/app/auth.py` `get_current_user()` is the only place identity is resolved. With `APP_ENV=hosted` it validates the `x-goog-iap-jwt-assertion` JWT (signature, expiry, audience) and never trusts the plain `x-goog-authenticated-user-email` header.
- Set `IAP_AUDIENCE` to the IAP audience string (`/projects/<NUM>/global/backendServices/<ID>` or `/projects/<NUM>/apps/<PROJECT_ID>`).
- Put the app behind IAP (Cloud Run / App Engine / load balancer) and block direct public access, so the header can only come from IAP.
- Every write stamps `created_by` / `updated_by` from this user, and history rows use `changed_by`.

## 3. Uploaded site-map images
Local: files in `data/uploads/`, served by `GET /api/site-maps/{id}/image`. Cloud Run's disk is not persistent, so move them to a Cloud Storage bucket: change the write in `add_map` and the read in `map_image` (`backend/app/main.py`); the rest of the app only uses the image URL.

## 4. Data migration
Export each collection (`/api/export/<collection>?format=json`) and load the JSON into the same-named Firestore collections keyed by the ID field (`request_id`, `material_id`, `site_map_id`, `marker_id`, `history_id`, `key`), or run the existing import via `bulk_create`. Then set the counters in `_counters` to the highest used number per collection. IDs are explicit and stable, so nothing is renumbered.

## 5. Other hosting items
- Run: `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`; build the frontend (`cd frontend && npm ci && npm run build`) in the image first.
- Env vars: see `.env.example` (`APP_ENV`, `GOOGLE_CLOUD_PROJECT`, `FIRESTORE_DATABASE`, `IAP_AUDIENCE`). `DATABASE_PATH` / `LOCAL_DEV_USER_EMAIL` are ignored when hosted.
- Demo data is only auto-seeded in local mode.
