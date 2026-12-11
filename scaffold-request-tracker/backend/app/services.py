import csv, io, re
from collections import Counter
from datetime import date, datetime
from .repository import COLLECTIONS, InvalidData, NotFound, Conflict, utcnow
from .schema import FIELDS, MATERIAL_FIELDS, DEFAULT_SETTINGS, CLOSED_STATUSES, SYSTEM_FIELDS

SYS = {"email": "system"}


# ---------- settings ----------
def init_settings(repo):
    for k, vals in DEFAULT_SETTINGS.items():
        if not repo.get_record("settings", k):
            repo.create_record("settings", {"key": k, "values": vals}, SYS)


def get_settings(repo):
    out = {k: list(v) for k, v in DEFAULT_SETTINGS.items()}
    for r in repo.list_records("settings"):
        out[r["key"]] = r["values"]
    return out


def save_setting(repo, key, values, user):
    if key not in DEFAULT_SETTINGS:
        raise NotFound("That list")
    clean = []
    for v in values:
        v = str(v).strip()
        if v and v not in clean:
            clean.append(v)
    if not clean:
        raise InvalidData("A list needs at least one value.")
    return repo.update_record("settings", key, {"values": clean}, user)


# ---------- validation ----------
def match_option(v, options):
    s = str(v).strip().lower()
    for o in options:
        if o.lower() == s:
            return o
    for o in options:  # "1" or "critical" for "1 - Critical"
        head, _, tail = o.partition(" - ")
        if tail and s in (head.strip().lower(), tail.strip().lower()):
            return o
    return None


DATE_FORMATS = ["%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%d-%b-%y", "%Y/%m/%d", "%b %d, %Y", "%m-%d-%Y"]


def parse_date(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    return None


def clean_fields(fields, opts, data, existing=None, partial=False):
    out, errors = {}, []
    for f in fields:
        n = f["name"]
        if f.get("readonly") or (partial and n not in data):
            continue
        v = data.get(n)
        if isinstance(v, str):
            v = v.strip()
        if v in ("", None):
            v = None
        elif f["type"] == "number":
            try:
                x = float(str(v).replace(",", ""))
                if x < 0:
                    raise ValueError
                v = int(x) if x.is_integer() else x
            except ValueError:
                errors.append(f"{f['label']} must be a positive number (got '{v}')")
                continue
        elif f["type"] == "date":
            p = parse_date(v)
            if not p:
                errors.append(f"{f['label']} is not a valid date (got '{v}')")
                continue
            v = p
        elif f["type"] == "select":
            m = match_option(v, opts[f["options"]])
            if m is None and not (existing and existing.get(n) == v):
                errors.append(f"{f['label']} '{v}' is not in the dropdown list")
                continue
            v = m or v
        elif not isinstance(v, str):
            v = str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)
        if f.get("required") and v is None:
            errors.append(f"{f['label']} is required")
        out[n] = v
    if errors:
        raise InvalidData("; ".join(errors))
    return out


def _defaults(opts, data):
    d = dict(data)
    if not d.get("status") and opts["statuses"]:
        d["status"] = opts["statuses"][0]
    if not d.get("priority") and opts["priorities"]:
        d["priority"] = opts["priorities"][min(2, len(opts["priorities"]) - 1)]
    if not d.get("date_requested"):
        d["date_requested"] = date.today().isoformat()
    return d


# ---------- history ----------
def _hist(rid, field, old, new, user):
    return {"request_id": rid, "field": field, "old_value": "" if old is None else str(old),
            "new_value": "" if new is None else str(new), "changed_by": user["email"], "changed_at": utcnow()}


def log(repo, entries, user):
    if entries:
        repo.bulk_create("history", entries, user)


# ---------- requests ----------
def _num(rid):
    m = re.fullmatch(r"SCF-(\d+)", rid or "")
    return int(m.group(1)) if m else 0


def create_request(repo, data, user, demo=False):
    opts = get_settings(repo)
    d = dict(data)
    rid = str(d.pop("request_id", "") or "").strip() or None
    cleaned = clean_fields(FIELDS, opts, _defaults(opts, d))
    if rid:
        if repo.get_record("requests", rid):
            raise InvalidData(f"Request {rid} already exists.")
        cleaned["request_id"] = rid
        repo.raise_counter("requests", _num(rid))
    if demo:
        cleaned["demo"] = True
    doc = repo.create_record("requests", cleaned, user)
    log(repo, [_hist(doc["request_id"], "(created)", None, f"{doc['request_type']} request", user)], user)
    return doc


def update_request(repo, rid, changes, version, user):
    if version is None:
        raise InvalidData("Missing record version. Please refresh and try again.")
    existing = repo.get_record("requests", rid)
    if not existing:
        raise NotFound("That request")
    cleaned = clean_fields(FIELDS, get_settings(repo), changes, existing=existing, partial=True)
    diff = {k: v for k, v in cleaned.items() if v != existing.get(k)}
    if not diff:
        if existing.get("version") != version:
            raise Conflict()
        return existing
    doc = repo.update_record("requests", rid, diff, user, expected_version=version)
    log(repo, [_hist(rid, k, existing.get(k), v, user) for k, v in diff.items()], user)
    return doc


def filter_requests(rows, p):
    q = (p.get("q") or "").lower().strip()
    tab = p.get("tab")
    out = []
    for r in rows:
        st = r.get("status")
        if tab == "active" and st in ("Modified", "Completed", "Cancelled"):
            continue
        if tab in ("modified", "completed", "cancelled") and st != tab.capitalize():
            continue
        if any(p.get(k) and r.get(k) != p[k] for k in ("request_type", "status", "priority")):
            continue
        if p.get("requested_by") and r.get("requested_by_name") != p["requested_by"]:
            continue
        if p.get("site") and p["site"].lower() not in " ".join(str(r.get(k) or "") for k in ("site", "area", "unit")).lower():
            continue
        nb = r.get("needed_by") or ""
        if p.get("date_from") and (not nb or nb < p["date_from"]):
            continue
        if p.get("date_to") and (not nb or nb > p["date_to"]):
            continue
        if q and q not in " ".join(str(r.get(f["name"]) or "") for f in FIELDS).lower():
            continue
        out.append(r)
    return out


# ---------- materials ----------
def create_material(repo, data, user, demo=False):
    rid = data.get("request_id")
    if not repo.get_record("requests", rid):
        raise InvalidData(f"Request {rid} does not exist.")
    d = clean_fields(MATERIAL_FIELDS, get_settings(repo), data)
    for k in ("quantity_required", "quantity_issued", "quantity_returned"):
        d[k] = d.get(k) or 0
    d["request_id"] = rid
    if demo:
        d["demo"] = True
    doc = repo.create_record("materials", d, user)
    log(repo, [_hist(rid, "material added", None, d["item_name"], user)], user)
    return doc


def update_material(repo, mid, changes, version, user):
    ex = repo.get_record("materials", mid)
    if not ex:
        raise NotFound("That material item")
    d = clean_fields(MATERIAL_FIELDS, get_settings(repo), changes, existing=ex, partial=True)
    for k in ("quantity_required", "quantity_issued", "quantity_returned"):
        if k in d:
            d[k] = d[k] or 0
    doc = repo.update_record("materials", mid, d, user, expected_version=version)
    log(repo, [_hist(ex["request_id"], f"material '{ex['item_name']}': {k}", ex.get(k), v, user)
               for k, v in d.items() if v != ex.get(k)], user)
    return doc


def delete_material(repo, mid, user):
    ex = repo.get_record("materials", mid)
    if not ex:
        raise NotFound("That material item")
    repo.soft_delete("materials", mid, user)
    log(repo, [_hist(ex["request_id"], "material removed", ex["item_name"], None, user)], user)


def material_summary(repo, p):
    reqs = {r["request_id"]: r for r in repo.list_records("requests")}
    include_closed = p.get("include_closed") in ("1", "true", True)
    q = (p.get("q") or "").lower()
    groups = {}
    for m in repo.list_records("materials"):
        r = reqs.get(m["request_id"])
        if not r or (not include_closed and r["status"] in CLOSED_STATUSES):
            continue
        if p.get("item_type") and m.get("item_type") != p["item_type"]:
            continue
        if p.get("request_id") and m["request_id"] != p["request_id"]:
            continue
        if q and q not in f"{m['item_name']} {m.get('size_or_spec') or ''}".lower():
            continue
        key = (m["item_name"].strip().lower(), (m.get("size_or_spec") or "").strip().lower(), (m.get("unit") or "").strip().lower())
        g = groups.setdefault(key, dict(item_name=m["item_name"], item_type=m.get("item_type"), size_or_spec=m.get("size_or_spec"),
                                        unit=m.get("unit"), required=0, issued=0, returned=0, requests=[]))
        g["required"] += m["quantity_required"] or 0
        g["issued"] += m["quantity_issued"] or 0
        g["returned"] += m["quantity_returned"] or 0
        if m["request_id"] not in g["requests"]:
            g["requests"].append(m["request_id"])
    rows = sorted(groups.values(), key=lambda g: (g["item_type"] or "", g["item_name"]))
    for g in rows:
        g["still_to_issue"] = max(g["required"] - g["issued"], 0)
        g["out_on_site"] = g["issued"] - g["returned"]
    return rows


# ---------- dashboard ----------
def dashboard(repo):
    rows = repo.list_records("requests")
    opts = get_settings(repo)
    today = date.today().isoformat()
    open_rows = [r for r in rows if r["status"] not in CLOSED_STATUSES]
    hi = set(opts["priorities"][:2])
    cnt = lambda key: dict(Counter((r.get(key) or "(none)") for r in rows).most_common())
    by_area = Counter(" / ".join(x for x in (r.get("site"), r.get("area")) if x) or "(none)" for r in rows)
    return {
        "total": len(rows), "open": len(open_rows),
        "overdue": sum(1 for r in open_rows if r.get("needed_by") and r["needed_by"] < today),
        "high_priority_open": sum(1 for r in open_rows if r["priority"] in hi),
        "by_status": cnt("status"), "by_type": cnt("request_type"), "by_priority": cnt("priority"),
        "by_requester": dict(Counter(r["requested_by_name"] for r in rows).most_common(10)),
        "by_area": dict(by_area.most_common(10)),
        "status_order": opts["statuses"], "priority_order": opts["priorities"],
    }


# ---------- export ----------
def export_rows(repo, collection):
    if collection not in COLLECTIONS:
        raise NotFound("That collection")
    rows = repo.list_records(collection)
    if collection == "requests":
        cols = [f["name"] for f in FIELDS] + SYSTEM_FIELDS
    else:
        cols = []
        for r in rows:
            for k in r:
                if k not in cols:
                    cols.append(k)
    return cols, rows


def to_csv(cols, rows):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(cols)
    for r in rows:
        w.writerow(["; ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else v) for v in (r.get(c) for c in cols)])
    return "﻿" + buf.getvalue()  # BOM so Excel opens UTF-8 correctly


# ---------- import ----------
ALIASES = {
    "requested_by_name": ["requestor", "requester", "requestedby", "name", "requestorname"],
    "requested_by_company_or_craft": ["company", "craft", "contractor", "companycraft"],
    "requested_by_email": ["email", "requesteremail"],
    "request_type": ["type", "requesttype", "scaffoldtype"],
    "reason": ["why", "description", "workdescription", "purpose", "reasonforrequest"],
    "scaffold_tag": ["tag", "tagnumber", "tagno", "scaffoldtagnumber", "scaffoldno"],
    "request_id": ["requestnumber", "requestno", "reqno", "id", "scfno"],
    "needed_by": ["needed", "neededbydate", "dateneeded", "duedate", "due"],
    "date_requested": ["requested", "requestdate"],
    "location_description": ["location"],
}
norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())


def suggest_mapping(headers):
    lookup = {}
    for f in FIELDS:
        for key in (f["name"], f["label"], *ALIASES.get(f["name"], [])):
            lookup.setdefault(norm(key), f["name"])
    used, out = set(), {}
    for h in headers:
        f = lookup.get(norm(h))
        out[h] = f if f and f not in used else ""
        if out[h]:
            used.add(f)
    return out


def read_table(data, filename, sheet=None):
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    sheets = []
    if ext in ("csv", "txt"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        rows = list(csv.reader(io.StringIO(text)))
    elif ext in ("xlsx", "xlsm"):
        import openpyxl
        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except Exception:
            raise InvalidData("That file could not be read as an Excel workbook.")
        sheets = wb.sheetnames
        if sheet and sheet not in sheets:
            raise InvalidData(f"Sheet '{sheet}' was not found.")
        ws = wb[sheet] if sheet else wb.worksheets[0]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        raise InvalidData("Please upload an .xlsx or .csv file (older .xls files: open and Save As .xlsx first).")
    numbered = [(i + 1, r) for i, r in enumerate(rows) if any(c not in (None, "") for c in r)]
    if not numbered:
        raise InvalidData("That file has no data.")
    headers = [str(h).strip() if h not in (None, "") else f"Column {i + 1}" for i, h in enumerate(numbered[0][1])]
    body = [(n, list(r) + [None] * (len(headers) - len(r))) for n, r in numbered[1:]]
    return sheets, headers, body


def run_import(repo, user, data, filename, sheet, mapping, dry_run):
    _, headers, body = read_table(data, filename, sheet)
    opts = get_settings(repo)
    cols = {headers.index(h): f for h, f in mapping.items() if f and h in headers}
    if "request_type" not in cols.values():
        raise InvalidData("Map a column to 'Type' (New / Modification / Demolition) before importing.")
    existing = {r["request_id"] for r in repo.list_records("requests", include_deleted=True)}
    seen, ok, errors, skipped = set(), [], [], 0
    for rownum, row in body:
        rec = {f: row[i] for i, f in cols.items()}
        rid = str(rec.pop("request_id", "") or "").strip()
        if rid and (rid in existing or rid in seen):
            skipped += 1
            continue
        try:
            d = clean_fields(FIELDS, opts, _defaults(opts, rec))
        except InvalidData as e:
            errors.append({"row": rownum, "message": e.message})
            continue
        if rid:
            d["request_id"] = rid
            seen.add(rid)
        ok.append(d)
    if not dry_run and ok:
        for d in ok:
            if d.get("request_id"):
                repo.raise_counter("requests", _num(d["request_id"]))
            else:
                d["request_id"] = repo.new_id("requests")
        docs = repo.bulk_create("requests", ok, user)
        repo.bulk_create("history", [_hist(d["request_id"], "(created)", None, "imported from " + filename, user) for d in docs], user)
    return {"added": len(ok), "skipped": skipped, "failed": len(errors), "errors": errors[:200],
            "total": len(body), "dry_run": dry_run}


# ---------- demo data ----------
DEMO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700"><rect width="1000" height="700" fill="#f4f6f7"/>
<g fill="#dfe5e7" stroke="#8a999e" stroke-width="2"><rect x="60" y="60" width="380" height="240"/><rect x="520" y="60" width="420" height="160"/>
<rect x="60" y="380" width="260" height="260"/><rect x="400" y="320" width="540" height="100"/><rect x="620" y="480" width="320" height="160"/></g>
<g font-family="sans-serif" font-size="22" fill="#44525a"><text x="80" y="95">DEMO Unit 100 - Process</text><text x="540" y="95">DEMO Tank Farm</text>
<text x="80" y="415">DEMO Utilities</text><text x="420" y="360">DEMO Pipe Rack</text><text x="640" y="520">DEMO Warehouse</text></g></svg>"""

# type, status, priority, days-to-needed-by, category, area, reason, who, company, tag, L, W, H, levels, marker state, x%, y%, materials
DEMO = [
    ("New", "Requested", "1 - Critical", -3, "Pipe work", "Unit 100", "Reactor R-101 flange replacement access", "Alex Demo", "Demo Mechanical", "DEMO-T001", 22, 40, 12, 4, "Current", 25, 45,
     [("Tube", "Tube", "6 ft", 40, 40, 10, "ea"), ("Coupler", "Coupler", "Swivel", 80, 80, 20, "ea"), ("Deck", "Deck", "Steel 7 ft", 12, 12, 0, "ea")]),
    ("Modification", "In Progress", "2 - High", 6, "Insulation", "Tank Farm", "Add platform level for tank insulation", "Blair Demo", "Demo Insulation", "DEMO-T002", 20, 20, 16, 3, "Being Modified", 72, 42,
     [("Tube", "Tube", "10 ft", 30, 10, 0, "ea"), ("Toe board", "Toe board", "7 ft", 8, 8, 0, "ea")]),
    ("Demolition", "Scheduled", "3 - Medium", 14, "Painting", "Pipe Rack", "Dismantle scaffold after painting complete", "Casey Demo", "Demo Painters", "DEMO-T003", 30, 8, 10, 2, "Being Demolished", 55, 54,
     [("Ladder", "Ladder", "Aluminium 12 ft", 2, 2, 2, "ea")]),
    ("New", "Approved", "3 - Medium", 21, "Electrical", "Utilities", "Access to MCC room conduit run", "Alex Demo", "Demo Electrical", "", 15, 6, 8, 2, "Planned", 22, 78,
     [("Base plate", "Base plate", "Adjustable", 16, 0, 0, "ea"), ("Tube", "Tube", "6 ft", 24, 0, 0, "ea")]),
    ("New", "Completed", "4 - Low", -20, "Inspection", "Warehouse", "Inspection platform for vessel V-12", "Dana Demo", "Demo QA", "DEMO-T005", 10, 10, 6, 1, "Current", 80, 78,
     [("Deck", "Deck", "Steel 7 ft", 6, 6, 6, "ea")]),
    ("Modification", "Blocked", "2 - High", -10, "Pipe work", "Unit 100", "Extend scaffold for line 4 replacement - waiting on permit", "Casey Demo", "Demo Mechanical", "DEMO-T002B", 12, 12, 14, 2, "Current", 35, 20,
     [("Coupler", "Coupler", "Right angle", 30, 0, 0, "ea")]),
]


def seed_demo(repo, user, upload_dir):
    if repo.list_records("requests", {"demo": True}):
        raise InvalidData("Demo data is already loaded.")
    upload_dir.mkdir(parents=True, exist_ok=True)
    mp = repo.create_record("site_maps", {"name": "DEMO - Plant Overview", "notes": "Fake demo map", "filename": "",
                                          "content_type": "image/svg+xml", "demo": True}, user)
    fn = f"{mp['site_map_id']}.svg"
    (upload_dir / fn).write_text(DEMO_SVG, encoding="utf-8")
    repo.update_record("site_maps", mp["site_map_id"], {"filename": fn}, user)
    for (typ, st, pr, days, cat, area, reason, who, comp, tag, L, W, H, lv, state, x, y, mats) in DEMO:
        r = create_request(repo, dict(
            request_type=typ, status=st, priority=pr, reason="[DEMO] " + reason, reason_category=cat, site="Demo Plant",
            area=area, scaffold_tag=tag, requested_by_name=who, requested_by_company_or_craft=comp,
            needed_by=date.fromordinal(date.today().toordinal() + days).isoformat(),
            length_ft=L, width_ft=W, height_ft=H, platform_levels=lv, notes="Fake demo record"), user, demo=True)
        for (name, itype, spec, rq, iss, ret, unit) in mats:
            create_material(repo, dict(request_id=r["request_id"], item_name=name, item_type=itype, size_or_spec=spec,
                                       quantity_required=rq, quantity_issued=iss, quantity_returned=ret, unit=unit), user, demo=True)
        repo.create_record("markers", {"request_id": r["request_id"], "site_map_id": mp["site_map_id"], "x": x, "y": y,
                                       "shape": "point", "width": 6, "height": 4, "state": state, "demo": True}, user)


def clear_demo(repo, upload_dir):
    demo_reqs = {r["request_id"] for r in repo.list_records("requests", {"demo": True}, include_deleted=True)}
    n = 0
    for c in ("requests", "materials", "markers", "site_maps", "history"):
        idf = COLLECTIONS[c][0]
        for r in repo.list_records(c, include_deleted=True):
            if r.get("demo") or (c in ("history", "materials", "markers") and r.get("request_id") in demo_reqs):
                if c == "site_maps" and r.get("filename"):
                    (upload_dir / r["filename"]).unlink(missing_ok=True)
                repo.hard_delete(c, r[idf])
                n += 1
    return n
