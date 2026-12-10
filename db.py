"""
Scaffold Management App — database layer.

Local: SQLite at data/scaffold_mgmt.db (DB_PATH env var).
GCP:   GCS-synced SQLite (see dbsync.py).  SQL is kept ANSI-plain so a future
       Postgres port needs only ? → %s and AUTOINCREMENT → SERIAL changes.
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "data", "scaffold_mgmt.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS companies (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL,
    type    TEXT NOT NULL DEFAULT 'subcontractor',  -- gc | subcontractor
    active  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS scaffold_requests (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    ref                 TEXT UNIQUE,                -- SR-0001
    -- Requesting company / person
    company_name        TEXT NOT NULL,
    requester_name      TEXT NOT NULL,
    requester_email     TEXT,
    requester_contact   TEXT,
    -- Location (2-level: sheet → zone; optional precise pin)
    sheet_code          TEXT NOT NULL,
    zone_code           TEXT NOT NULL,
    zone_name           TEXT,
    loc_x               REAL,                       -- 0-1 within zone bbox (optional)
    loc_y               REAL,
    location_note       TEXT,
    -- Scaffold details
    scaffold_type       TEXT NOT NULL,
    quantity            REAL NOT NULL,
    unit                TEXT NOT NULL,
    purpose             TEXT NOT NULL,
    -- Requested dates
    requested_start     TEXT NOT NULL,
    requested_removal   TEXT NOT NULL,
    priority            TEXT NOT NULL DEFAULT 'Normal',
    access_constraints  TEXT,
    notes               TEXT,
    work_order_ref      TEXT,
    -- Lifecycle status
    status              TEXT NOT NULL DEFAULT 'submitted',
    -- GC approval fields (kept separate from requested values)
    approved_quantity   REAL,
    approved_unit       TEXT,
    approved_start      TEXT,
    approved_removal    TEXT,
    approved_by         TEXT,
    approved_at         TEXT,
    approval_notes      TEXT,
    approval_conditions TEXT,
    -- Checkout / installation
    checkout_by         TEXT,
    checkout_at         TEXT,
    installed_by        TEXT,
    installed_at        TEXT,
    -- Removal
    ready_removal_by    TEXT,
    ready_removal_at    TEXT,
    removal_notes       TEXT,
    removal_verified_by TEXT,
    removal_verified_at TEXT,
    -- Timestamps
    submitted_at        TEXT NOT NULL,
    created_by          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_req_status ON scaffold_requests(status);
CREATE INDEX IF NOT EXISTS ix_req_zone   ON scaffold_requests(zone_code);
CREATE INDEX IF NOT EXISTS ix_req_sheet  ON scaffold_requests(sheet_code);

CREATE TABLE IF NOT EXISTS request_attachments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id      INTEGER NOT NULL REFERENCES scaffold_requests(id) ON DELETE CASCADE,
    filename        TEXT NOT NULL,
    storage_key     TEXT NOT NULL,
    content_type    TEXT,
    size_bytes      INTEGER,
    uploaded_by     TEXT,
    uploaded_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_att_req ON request_attachments(request_id);

CREATE TABLE IF NOT EXISTS request_history (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id  INTEGER NOT NULL REFERENCES scaffold_requests(id) ON DELETE CASCADE,
    at          TEXT NOT NULL,
    by          TEXT,
    action      TEXT NOT NULL,
    detail      TEXT
);
CREATE INDEX IF NOT EXISTS ix_hist_req ON request_history(request_id);
"""

# Fields a GC coordinator can edit via PUT /api/requests/{id}
EDITABLE = [
    "company_name", "requester_name", "requester_email", "requester_contact",
    "sheet_code", "zone_code", "zone_name", "loc_x", "loc_y", "location_note",
    "scaffold_type", "quantity", "unit", "purpose",
    "date_requested", "requested_start", "requested_removal", "priority",
    "access_constraints", "notes", "work_order_ref",
]


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@contextmanager
def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    with connect() as con:
        con.executescript(SCHEMA)
        # Lightweight migration: date the requester says the request was made
        cols = [r["name"] for r in con.execute("PRAGMA table_info(scaffold_requests)")]
        if "date_requested" not in cols:
            con.execute("ALTER TABLE scaffold_requests ADD COLUMN date_requested TEXT")


def _row(r):
    return dict(r) if r is not None else None


def _log(con, request_id, by, action, detail=None):
    con.execute(
        "INSERT INTO request_history(request_id, at, by, action, detail) VALUES (?,?,?,?,?)",
        (request_id, now_iso(), by, action, detail),
    )


# ───────────────────── companies ─────────────────────

def list_companies():
    with connect() as con:
        return [_row(r) for r in con.execute("SELECT * FROM companies WHERE active=1 ORDER BY name")]


def create_company(name, ctype="subcontractor"):
    with connect() as con:
        cur = con.execute("INSERT INTO companies(name, type) VALUES (?,?)", (name, ctype))
        return cur.lastrowid


# ───────────────────── requests ──────────────────────

def list_requests(sheet=None, zone=None, status=None, company=None, q=None, deadline_band=None):
    sql = "SELECT * FROM scaffold_requests WHERE 1=1"
    args = []
    if sheet:
        sql += " AND sheet_code = ?"; args.append(sheet)
    if zone:
        sql += " AND zone_code = ?"; args.append(zone)
    if status:
        if status == "active":
            sql += " AND status IN ('approved','checked_out','installed','ready_removal')"
        elif status == "pending":
            sql += " AND status IN ('submitted','under_review','needs_info')"
        elif status == "overdue":
            sql += " AND status IN ('installed','ready_removal') AND approved_removal < ?"
            args.append(now_iso()[:10])
        else:
            sql += " AND status = ?"; args.append(status)
    if company:
        sql += " AND company_name LIKE ?"; args.append(f"%{company}%")
    if q:
        like = f"%{q}%"
        sql += """ AND (ref LIKE ? OR company_name LIKE ? OR requester_name LIKE ?
                   OR scaffold_type LIKE ? OR purpose LIKE ? OR zone_code LIKE ?
                   OR zone_name LIKE ? OR location_note LIKE ?)"""
        args += [like] * 8
    sql += " ORDER BY submitted_at DESC, id DESC"
    with connect() as con:
        return [_row(r) for r in con.execute(sql, args)]


def get_request(rid):
    with connect() as con:
        r = _row(con.execute("SELECT * FROM scaffold_requests WHERE id = ?", (rid,)).fetchone())
        if not r:
            return None
        r["attachments"] = [_row(x) for x in con.execute(
            "SELECT * FROM request_attachments WHERE request_id = ? ORDER BY id", (rid,))]
        r["history"] = [_row(x) for x in con.execute(
            "SELECT * FROM request_history WHERE request_id = ? ORDER BY id", (rid,))]
        return r


def create_request(data, by):
    ts = now_iso()
    with connect() as con:
        cur = con.execute(
            """INSERT INTO scaffold_requests(
                company_name, requester_name, requester_email, requester_contact,
                sheet_code, zone_code, zone_name, loc_x, loc_y, location_note,
                scaffold_type, quantity, unit, purpose,
                requested_start, requested_removal, priority, access_constraints, notes, work_order_ref,
                date_requested, status, submitted_at, created_by, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'submitted',?,?,?,?)""",
            (data["company_name"], data["requester_name"], data.get("requester_email"),
             data.get("requester_contact"), data["sheet_code"], data["zone_code"],
             data.get("zone_name"), data.get("loc_x"), data.get("loc_y"), data.get("location_note"),
             data["scaffold_type"], float(data["quantity"]), data["unit"], data["purpose"],
             data["requested_start"], data["requested_removal"],
             data.get("priority", "Normal"), data.get("access_constraints"), data.get("notes"),
             data.get("work_order_ref"), data.get("date_requested") or ts[:10], ts, by, ts, ts),
        )
        rid = cur.lastrowid
        con.execute("UPDATE scaffold_requests SET ref = ? WHERE id = ?", (f"SR-{rid:04d}", rid))
        _log(con, rid, by, "submitted", f"New request: {data['scaffold_type']} × {data['quantity']} {data['unit']}")
    return rid


def update_request(rid, data, by):
    fields = {k: (data[k] if data[k] not in ("", None) else None) for k in EDITABLE if k in data}
    if not fields:
        return
    with connect() as con:
        old = _row(con.execute("SELECT * FROM scaffold_requests WHERE id = ?", (rid,)).fetchone())
        changed = [k for k, v in fields.items() if str(old.get(k) or "") != str(v or "")]
        if not changed:
            return
        sets = ", ".join(f"{k} = ?" for k in changed)
        con.execute(f"UPDATE scaffold_requests SET {sets}, updated_at = ? WHERE id = ?",
                    [fields[k] for k in changed] + [now_iso(), rid])
        _log(con, rid, by, "edited", "Changed: " + ", ".join(changed))


def _transition(con, rid, by, new_status, action, detail, **extra_sets):
    sets = ", ".join(f"{k} = ?" for k in extra_sets) + (", " if extra_sets else "")
    con.execute(
        f"UPDATE scaffold_requests SET {sets}status = ?, updated_at = ? WHERE id = ?",
        list(extra_sets.values()) + [new_status, now_iso(), rid],
    )
    _log(con, rid, by, action, detail)


def approve_request(rid, data, by):
    ts = now_iso()
    with connect() as con:
        _transition(con, rid, by, "approved", "approved",
                    f"Approved {data.get('approved_quantity')} {data.get('approved_unit')} until {data.get('approved_removal')}",
                    approved_quantity=data.get("approved_quantity"), approved_unit=data.get("approved_unit"),
                    approved_start=data.get("approved_start"), approved_removal=data.get("approved_removal"),
                    approved_by=by, approved_at=ts,
                    approval_notes=data.get("approval_notes"), approval_conditions=data.get("approval_conditions"))


def deny_request(rid, reason, by):
    with connect() as con:
        _transition(con, rid, by, "denied", "denied", reason or "No reason given")


def return_for_info(rid, comment, by):
    with connect() as con:
        _transition(con, rid, by, "needs_info", "needs_info", comment or "")


def checkout_request(rid, by, notes=None):
    ts = now_iso()
    with connect() as con:
        _transition(con, rid, by, "checked_out", "checked_out",
                    notes or "Scaffold checked out / material issued",
                    checkout_by=by, checkout_at=ts)


def install_request(rid, by, install_date=None, notes=None):
    ts = install_date or now_iso()
    with connect() as con:
        _transition(con, rid, by, "installed", "installed",
                    notes or "Scaffold installed / in use",
                    installed_by=by, installed_at=ts)


def ready_removal_request(rid, by, notes=None):
    ts = now_iso()
    with connect() as con:
        _transition(con, rid, by, "ready_removal", "ready_removal",
                    notes or "Scaffold marked ready for removal",
                    ready_removal_by=by, ready_removal_at=ts)


def verify_removal_request(rid, by, notes=None, removal_date=None):
    ts = removal_date or now_iso()
    with connect() as con:
        _transition(con, rid, by, "closed", "removal_verified",
                    notes or "Removal verified — record closed",
                    removal_verified_by=by, removal_verified_at=ts,
                    removal_notes=notes)


def cancel_request(rid, by, reason=None):
    with connect() as con:
        _transition(con, rid, by, "cancelled", "cancelled", reason or "")


def delete_request(rid):
    with connect() as con:
        keys = [r["storage_key"] for r in con.execute(
            "SELECT storage_key FROM request_attachments WHERE request_id=?", (rid,))]
        con.execute("DELETE FROM scaffold_requests WHERE id = ?", (rid,))
    return keys


# ───────────────────── attachments ───────────────────

def add_attachment(rid, filename, key, ctype, size, by):
    with connect() as con:
        cur = con.execute(
            """INSERT INTO request_attachments(request_id, filename, storage_key,
               content_type, size_bytes, uploaded_by, uploaded_at) VALUES (?,?,?,?,?,?,?)""",
            (rid, filename, key, ctype, size, by, now_iso()),
        )
        _log(con, rid, by, "attachment", f"Added {filename}")
        return cur.lastrowid


def get_attachment(aid):
    with connect() as con:
        return _row(con.execute("SELECT * FROM request_attachments WHERE id = ?", (aid,)).fetchone())


def delete_attachment(aid, by):
    with connect() as con:
        a = _row(con.execute("SELECT * FROM request_attachments WHERE id = ?", (aid,)).fetchone())
        if a:
            con.execute("DELETE FROM request_attachments WHERE id = ?", (aid,))
            _log(con, a["request_id"], by, "attachment", f"Removed {a['filename']}")
        return a


# ───────────────────── dashboard ─────────────────────

def dashboard_stats():
    today = now_iso()[:10]
    with connect() as con:
        def count(where, args=()):
            return con.execute(f"SELECT COUNT(*) FROM scaffold_requests WHERE {where}", args).fetchone()[0]
        return {
            "total":          count("1=1"),
            "pending":        count("status IN ('submitted','under_review','needs_info')"),
            "approved":       count("status = 'approved'"),
            "active":         count("status IN ('checked_out','installed','ready_removal')"),
            "due_soon":       count("status IN ('installed','ready_removal') AND approved_removal BETWEEN ? AND date(?,'+7 days')", (today, today)),
            "overdue":        count("status IN ('installed','ready_removal') AND approved_removal < ?", (today,)),
            "ready_removal":  count("status = 'ready_removal'"),
            "closed":         count("status IN ('closed','denied','cancelled')"),
        }


def recent_activity(n=20):
    with connect() as con:
        rows = con.execute(
            """SELECT h.*, r.ref, r.company_name, r.scaffold_type
               FROM request_history h
               JOIN scaffold_requests r ON r.id = h.request_id
               ORDER BY h.id DESC LIMIT ?""", (n,),
        ).fetchall()
        return [_row(r) for r in rows]
