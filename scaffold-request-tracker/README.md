# Scaffold Request Tracker

Track New / Modification / Demolition scaffold requests: who asked, why, priority, status, map location and materials.
React (Vite) frontend + FastAPI backend + SQLite (local). One port: <http://localhost:8000>.

## Launch (Windows)
1. Install **Python 3.10+** and **Node.js LTS** (once).
2. Double-click **`start.bat`**. First run installs everything and builds the web page (a few minutes); the browser opens by itself.
3. **Keep the black window open while using the app. Close it when you are done.**

All data is saved in `data/app.db` (uploaded maps in `data/uploads/`). Back up that `data` folder to back up everything.
Settings are in `.env` (copied from `.env.example` on first run). The first launch loads a few clearly fake **DEMO** records:
remove them any time with **Settings -> Demo data -> Clear demo data** (real data is untouched).

> Local mode runs on your own computer only (`127.0.0.1`) and records every change under `LOCAL_DEV_USER_EMAIL`.
> Separate per-person names in the history need the hosted deployment (company login), see below.

## Using it
- **Requests**: filter / sort / search, tabs Active / Modified / Completed / Cancelled, overdue rows highlighted, "By person / company" summary, Export CSV of the current filtered view. Click a row for the detail drawer (details, materials, history).
- **Map**: upload a plan image in Settings, then place requests as points or rectangles, drag to move, colour = state, layer toggles for Current / Planned / etc.
- **Materials**: combined required / issued / returned totals across active requests, exportable.
- **Dashboard**: counts by status, type, priority, requester, area; overdue and high-priority.
- **Editing together**: if someone else saved a record first, your save is refused with a "changed by someone else" message instead of overwriting. Pages refresh every 30 s.
- **Cancel / delete**: cancelling sets status Cancelled; delete is a soft delete (hidden, kept in the database).

## Import from Excel / CSV
**Import/Export** tab -> choose a `.xlsx` or `.csv` (first row = headers; pick the sheet if there are several) -> check the preview and map each column to a field ->
**Check for errors** (imports nothing) -> **Import**. You get a summary of rows added, skipped (Request ID already exists) and failed (with row numbers).
Type / Status / Priority / Reason category values must match the dropdown lists (add missing ones in Settings first). A column mapped to *Request ID* keeps your existing numbers; otherwise `SCF-####` numbers are assigned (temporary scheme until a real tracking number is chosen).

## Export
Every collection: `/api/export/<requests|materials|site_maps|markers|history|settings>?format=csv|json` (also on the Import/Export tab).

## Development
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload      # API on :8000
cd frontend && npm install && npm run dev                                # UI on :5173 (proxies /api)
```
Layout: `backend/app/` (`main.py` routes, `services.py` rules, `repository.py` interface, `sqlite_repo.py`, `firestore_repo.py`, `auth.py`, `schema.py` fields/defaults), `frontend/src/`.
Routes never touch the database directly: everything goes through `AppRepository`.

## Deploying to company hosting
See **MIGRATION_NOTES.md** (Firestore repository, Google IAP login, file storage for maps).

## Not built yet
Cost / manhour / invoice tracking from the sample workbook (planned as a later module, per the spec).
