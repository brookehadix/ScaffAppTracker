"""
Scaffold Management App — local prototype server.

Pure Python standard library (3.9+): no pip installs needed locally.
    python server.py            -> http://localhost:8000
    set PORT=8080 & python server.py

API summary:
    GET    /api/meta
    GET    /api/stats
    GET    /api/activity
    GET    /api/companies
    POST   /api/companies
    GET    /api/requests?sheet=&zone=&status=&company=&q=
    POST   /api/requests
    GET    /api/requests/{id}
    PUT    /api/requests/{id}
    DELETE /api/requests/{id}
    POST   /api/requests/{id}/approve
    POST   /api/requests/{id}/deny
    POST   /api/requests/{id}/needs_info
    POST   /api/requests/{id}/checkout
    POST   /api/requests/{id}/install
    POST   /api/requests/{id}/ready_removal
    POST   /api/requests/{id}/verify_removal
    POST   /api/requests/{id}/cancel
    POST   /api/requests/{id}/attachments
    POST   /api/uploads/{uid}/{n}
    GET    /api/attachments/{id}
    DELETE /api/attachments/{id}?by=
    GET    /api/export.csv
    GET    /api/me
    GET    /api/storage-info
"""
import base64
import binascii
import csv
import io
import json
import mimetypes
import os
import re
import sys
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import db
import dbsync
from storage import GCSStorage, STATUS as STORAGE_STATUS, get_storage

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC   = os.path.join(BASE_DIR, "static")
MAX_BODY = 60 * 1024 * 1024
MAX_PART = 2 * 1024 * 1024
MAX_PARTS = 400
UPLOAD_ID = re.compile(r"[0-9a-f]{16,32}")


def read_version():
    for var in ("APP_VERSION", "PROTOTYPE_VERSION", "IMAGE_TAG", "VERSION"):
        if os.environ.get(var):
            return os.environ[var]
    g = os.path.join(BASE_DIR, ".git")
    try:
        packed, last = {}, None
        if os.path.isfile(os.path.join(g, "packed-refs")):
            for line in open(os.path.join(g, "packed-refs")):
                line = line.strip()
                if line.startswith("^") and last:
                    packed[last + "^{}"] = line[1:]
                elif line and not line.startswith("#"):
                    sha, last = line.split(" ", 1)
                    packed[last] = sha
        head = open(os.path.join(g, "HEAD")).read().strip()
        if head.startswith("ref:"):
            head_ref = head[4:].strip()
            p = os.path.join(g, *head_ref.split("/"))
            head = (open(p).read().strip() if os.path.isfile(p) else packed.get(head_ref)) or ""
        names = {r[len("refs/tags/"):].removesuffix("^{}") for r in packed if r.startswith("refs/tags/")}
        hits = [t for t in names if head in (packed.get(f"refs/tags/{t}"), packed.get(f"refs/tags/{t}^{{}}"))]
        tag = hits[0] if hits else (next(iter(names)) if len(names) == 1 else None)
        return f"{tag} ({head[:7]})" if tag else f"dev ({head[:7]})"
    except Exception:
        return "dev"


APP_VERSION = read_version()
STORE = get_storage()
SYNC  = dbsync.DBSync(STORE.bucket, STORE.prefix) if isinstance(STORE, GCSStorage) else dbsync.DBSync()

with open(os.path.join(BASE_DIR, "config.json"), encoding="utf-8") as f:
    CONFIG = json.load(f)
with open(os.path.join(STATIC, "plan", "areas.json"), encoding="utf-8") as f:
    PLAN = json.load(f)


def storage_summary():
    ok = SYNC.enabled and not SYNC.last_error
    return {
        "persistent": ok,
        "message": ("Saved to Cloud Storage" if ok
                    else ("Cloud Storage save failed: " + SYNC.last_error if SYNC.enabled
                          else STORAGE_STATUS["error"] or "Running with local storage only")),
    }


def storage_info():
    keep = ("BUCKET", "PROJECT", "K_SERVICE", "K_REVISION", "STORAGE")
    return {**storage_summary(), "version": APP_VERSION, "storage": STORAGE_STATUS, "database": SYNC.info(),
            "env_values": {k: v for k, v in os.environ.items() if any(s in k.upper() for s in keep)},
            "env_names": sorted(os.environ)}


def current_user(handler, body=None):
    iap = handler.headers.get("X-Goog-Authenticated-User-Email", "")
    if iap:
        return iap.split(":")[-1]
    return (body or {}).get("by") or handler.headers.get("X-User-Name") or "unknown"


class Handler(BaseHTTPRequestHandler):
    server_version = "ScaffoldMgmt/1.0"
    timeout = 60

    def _send(self, code, body=b"", ctype="application/json", extra=None):
        if getattr(self, "_held", None) is not None:
            self._held.append((code, body, ctype, extra))
            return
        if isinstance(body, (dict, list)):
            body = json.dumps(body, default=str).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _err(self, code, msg):
        self._send(code, {"error": msg})

    def _read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ValueError("Request too large (60 MB max)")
        raw = self.rfile.read(n) if n else b""
        if len(raw) < n:
            raise ValueError("Upload was cut off; please try again.")
        return raw

    def _json(self):
        raw = self._raw if getattr(self, "_raw", None) is not None else self._read_body()
        return json.loads(raw or b"{}")

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.command, self.path))

    def _write(self, fn):
        try:
            self._raw = self._read_body()
        except Exception as e:
            SYNC.note_error("reading upload: " + str(e))
            return self._err(400, str(e) if isinstance(e, ValueError) else "Could not read upload: " + str(e))
        if not SYNC.lock.acquire(timeout=45):
            SYNC.note_error("save lock busy for 45 s")
            return self._err(503, "The app is busy saving another change. Please try again.")
        self._held, self._after = [], []
        SYNC.busy_since = time.time()
        try:
            SYNC.refresh(force=True)
            fn()
            if self._held and self._held[0][0] < 400:
                SYNC.push()
            else:
                SYNC.gen = None
        except dbsync.Conflict as e:
            self._held = [(409, {"error": str(e)}, "application/json", None)]
            self._after = []
        except Exception as e:
            SYNC.gen = None
            SYNC.note_error("save: " + str(e))
            self._held = [(500, {"error": "Could not save: " + str(e)}, "application/json", None)]
            self._after = []
        finally:
            SYNC.last_write_s = round(time.time() - SYNC.busy_since, 2)
            SYNC.busy_since = None
            SYNC.lock.release()
        held, self._held = self._held, None
        self._send(*(held[0] if held else (500, {"error": "No response"})))
        for key in self._after:
            STORE.delete(key)

    def _upload_part(self, upload_id, index):
        try:
            body = json.loads(self._read_body() or b"{}")
            data = base64.b64decode(body.get("data_b64") or "", validate=True)
            if not data or len(data) > MAX_PART:
                raise ValueError("Upload piece is empty or too large")
            STORE.save_part(upload_id, index, data)
            return self._send(200, {"ok": True, "bytes": len(data)})
        except (ValueError, binascii.Error) as e:
            return self._err(400, str(e))
        except Exception as e:
            return self._err(500, "Could not store upload: " + str(e))

    def _collect_attachments(self, items):
        files = []
        for a in items or []:
            if a.get("upload_id"):
                uid, parts = str(a["upload_id"]), int(a.get("parts") or 0)
                if not UPLOAD_ID.fullmatch(uid) or not 1 <= parts <= MAX_PARTS:
                    raise ValueError("Bad attachment reference")
                data = STORE.take_parts(uid, parts)
            else:
                data = base64.b64decode(a["data_b64"].split(",")[-1])
            files.append((a["filename"], a.get("content_type"), data))
        return files

    def _save_attachments(self, rid, files, by):
        for filename, ctype, data in files:
            key = STORE.save(rid, filename, data, ctype)
            db.add_attachment(rid, filename, key, ctype, len(data), by)

    # ───────── routing ─────────

    def do_GET(self):
        u = urlparse(self.path)
        path = u.path
        qs = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if path.startswith("/api/"):
                try:
                    SYNC.refresh()
                except dbsync.Busy:
                    pass
                except Exception as e:
                    SYNC.last_error = "download failed: " + str(e)[:200]
                    SYNC.note_error(SYNC.last_error)

            if path == "/api/storage-info":
                return self._send(200, storage_info())

            if path == "/api/me":
                iap = self.headers.get("X-Goog-Authenticated-User-Email", "")
                email = iap.split(":")[-1] if iap else ""
                name  = email.split("@")[0].replace(".", " ").title() if email else ""
                return self._send(200, {"email": email, "name": name})

            if path == "/api/meta":
                return self._send(200, {
                    "config": CONFIG, "version": APP_VERSION,
                    "storage": storage_summary(),
                })

            if path == "/api/stats":
                return self._send(200, db.dashboard_stats())

            if path == "/api/activity":
                n = int(qs.get("n", 20))
                return self._send(200, db.recent_activity(n))

            if path == "/api/companies":
                return self._send(200, db.list_companies())

            if path == "/api/requests":
                return self._send(200, db.list_requests(
                    sheet=qs.get("sheet"), zone=qs.get("zone"),
                    status=qs.get("status"), company=qs.get("company"), q=qs.get("q"),
                ))

            m = re.fullmatch(r"/api/requests/(\d+)", path)
            if m:
                r = db.get_request(int(m.group(1)))
                return self._send(200, r) if r else self._err(404, "Not found")

            m = re.fullmatch(r"/api/attachments/(\d+)", path)
            if m:
                a = db.get_attachment(int(m.group(1)))
                if not a:
                    return self._err(404, "Not found")
                disp = "inline" if (a["content_type"] or "").startswith("image/") else "attachment"
                return self._send(200, STORE.load(a["storage_key"]),
                                  a["content_type"] or "application/octet-stream",
                                  {"Content-Disposition": f'{disp}; filename="{a["filename"]}"'})

            if path == "/api/export.csv":
                return self._export_csv()

            return self._static(path)
        except Exception as e:
            return self._err(500, str(e))

    do_HEAD = do_GET

    def do_POST(self):
        m = re.fullmatch(r"/api/uploads/([0-9a-f]{16,32})/(\d{1,3})", urlparse(self.path).path)
        if m:
            return self._upload_part(m.group(1), int(m.group(2)))
        self._write(self._post)

    def do_PUT(self):
        self._write(self._put)

    def do_DELETE(self):
        self._write(self._delete)

    def _post(self):
        path = urlparse(self.path).path
        try:
            body = self._json()
            by   = current_user(self, body)

            # ── companies ──
            if path == "/api/companies":
                name = (body.get("name") or "").strip()
                if not name:
                    return self._err(400, "Company name required")
                cid = db.create_company(name, body.get("type", "subcontractor"))
                return self._send(201, {"id": cid, "name": name})

            # ── new request ──
            if path == "/api/requests":
                required = ["company_name", "requester_name", "sheet_code", "zone_code",
                            "scaffold_type", "quantity", "unit", "purpose",
                            "requested_start", "requested_removal"]
                missing = [k for k in required if not body.get(k)]
                if missing:
                    return self._err(400, "Missing: " + ", ".join(missing))
                files = self._collect_attachments(body.get("attachments"))
                rid = db.create_request(body, by)
                self._save_attachments(rid, files, by)
                return self._send(201, db.get_request(rid))

            # ── request sub-actions ──
            m = re.fullmatch(r"/api/requests/(\d+)/(approve|deny|needs_info|checkout|install|ready_removal|verify_removal|cancel|attachments)", path)
            if m:
                rid, action = int(m.group(1)), m.group(2)
                if not db.get_request(rid):
                    return self._err(404, "Not found")

                if action == "attachments":
                    self._save_attachments(rid, self._collect_attachments(body.get("attachments")), by)
                elif action == "approve":
                    missing = [k for k in ("approved_quantity", "approved_unit", "approved_removal") if not body.get(k)]
                    if missing:
                        return self._err(400, "Approval requires: " + ", ".join(missing))
                    db.approve_request(rid, body, by)
                elif action == "deny":
                    db.deny_request(rid, body.get("reason"), by)
                elif action == "needs_info":
                    db.return_for_info(rid, body.get("comment"), by)
                elif action == "checkout":
                    db.checkout_request(rid, by, body.get("notes"))
                elif action == "install":
                    db.install_request(rid, by, body.get("install_date"), body.get("notes"))
                elif action == "ready_removal":
                    db.ready_removal_request(rid, by, body.get("notes"))
                elif action == "verify_removal":
                    db.verify_removal_request(rid, by, body.get("notes"), body.get("removal_date"))
                elif action == "cancel":
                    db.cancel_request(rid, by, body.get("reason"))

                return self._send(200, db.get_request(rid))

            return self._err(404, "Not found")
        except ValueError as e:
            return self._err(400, str(e))
        except Exception as e:
            return self._err(500, str(e))

    def _put(self):
        path = urlparse(self.path).path
        try:
            body = self._json()
            m = re.fullmatch(r"/api/requests/(\d+)", path)
            if not m:
                return self._err(404, "Not found")
            rid = int(m.group(1))
            if not db.get_request(rid):
                return self._err(404, "Not found")
            db.update_request(rid, body, current_user(self, body))
            return self._send(200, db.get_request(rid))
        except Exception as e:
            return self._err(500, str(e))

    def _delete(self):
        u = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            m = re.fullmatch(r"/api/requests/(\d+)", u.path)
            if m:
                self._after += db.delete_request(int(m.group(1)))
                return self._send(200, {"ok": True})
            m = re.fullmatch(r"/api/attachments/(\d+)", u.path)
            if m:
                a = db.delete_attachment(int(m.group(1)), current_user(self, {"by": qs.get("by")}))
                if a:
                    self._after.append(a["storage_key"])
                return self._send(200, {"ok": True})
            return self._err(404, "Not found")
        except Exception as e:
            return self._err(500, str(e))

    def _static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            return self._err(404, "Not found")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        with open(full, "rb") as f:
            data = f.read()
        extra = {"Cache-Control": "max-age=3600"} if "/plan/" in full.replace("\\", "/") else None
        self._send(200, data, ctype, extra)

    def _export_csv(self):
        rows = db.list_requests()
        cols = ["ref", "status", "company_name", "requester_name", "requester_email",
                "sheet_code", "zone_code", "zone_name", "loc_x", "loc_y", "location_note",
                "scaffold_type", "quantity", "unit", "purpose",
                "requested_start", "requested_removal", "priority",
                "approved_quantity", "approved_unit", "approved_start", "approved_removal",
                "approved_by", "approved_at", "approval_notes",
                "checkout_at", "installed_at", "ready_removal_at",
                "removal_verified_at", "removal_verified_by",
                "submitted_at", "created_by", "work_order_ref", "notes"]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
        self._send(200, buf.getvalue().encode("utf-8-sig"), "text/csv",
                   {"Content-Disposition": 'attachment; filename="Scaffold_Requests.csv"'})


def main():
    try:
        SYNC.refresh(force=True)
    except Exception as e:
        SYNC.enabled = False
        STORAGE_STATUS["error"] = "Could not read database from Cloud Storage: " + str(e)[:200]
    fresh = not os.path.exists(db.DB_PATH)
    db.init()
    if fresh and os.environ.get("NO_SEED", "") not in ("1", "true", "yes"):
        try:
            import seed
            n = seed.seed()
            if n:
                print(f"Loaded {n} demo scaffold requests (set NO_SEED=1 to start empty)")
        except Exception as e:
            print(f"Seed skipped: {e}")
    if SYNC.enabled and SYNC.gen == 0:
        try:
            SYNC.push()
        except Exception as e:
            SYNC.last_error = SYNC.last_error or str(e)[:200]
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "127.0.0.1")
    where = f"gs://{STORAGE_STATUS['bucket']}/{SYNC.blob_name}" if SYNC.enabled else db.DB_PATH
    print(f"Scaffold Management App running at http://localhost:{port}  (DB: {where})")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
