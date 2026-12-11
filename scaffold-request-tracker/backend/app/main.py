import json, logging
from contextlib import asynccontextmanager
from fastapi import Body, Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from . import config, services as svc
from .auth import get_current_user
from .repository import AppError, InvalidData, NotFound
from .schema import FIELDS, MATERIAL_FIELDS, SETTING_LABELS, CLOSED_STATUSES, MARKER_STATES, SYSTEM_FIELDS

log = logging.getLogger("scaffold")


def make_repository():
    if config.APP_ENV == "hosted":
        from .firestore_repo import FirestoreAppRepository
        return FirestoreAppRepository(config.GOOGLE_CLOUD_PROJECT, config.FIRESTORE_DATABASE)
    from .sqlite_repo import SQLiteAppRepository
    return SQLiteAppRepository(config.DATABASE_PATH)


repo = make_repository()


@asynccontextmanager
async def lifespan(app):
    svc.init_settings(repo)
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    if config.APP_ENV == "local" and not repo.get_meta("demo_seeded"):
        repo.set_meta("demo_seeded", "1")
        if not repo.list_records("requests"):
            svc.seed_demo(repo, {"email": "demo"}, config.UPLOAD_DIR)
    yield


app = FastAPI(title="Scaffold Request Tracker", lifespan=lifespan)


@app.exception_handler(AppError)
async def app_error(_, e: AppError):
    return JSONResponse({"detail": e.message}, status_code=e.status)


@app.exception_handler(Exception)
async def unexpected(_, e: Exception):
    log.exception("Unhandled error")
    return JSONResponse({"detail": "Something went wrong on the server. Please try again, and tell the app owner if it keeps happening."}, status_code=500)


U = Depends(get_current_user)


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/me")
def me(user=U):
    return {**user, "env": config.APP_ENV}


@app.get("/api/schema")
def schema(user=U):
    return {"fields": FIELDS, "material_fields": MATERIAL_FIELDS, "settings": svc.get_settings(repo),
            "setting_labels": SETTING_LABELS, "closed_statuses": CLOSED_STATUSES, "marker_states": MARKER_STATES}


# ---- requests ----
@app.get("/api/requests")
def list_requests(request: Request, user=U):
    return svc.filter_requests(repo.list_records("requests"), dict(request.query_params))


@app.post("/api/requests", status_code=201)
def create_request(body: dict = Body(...), user=U):
    return svc.create_request(repo, body, user)


@app.get("/api/requests/{rid}")
def get_request(rid: str, user=U):
    r = repo.get_record("requests", rid)
    if not r:
        raise NotFound("That request")
    return r


@app.patch("/api/requests/{rid}")
def patch_request(rid: str, body: dict = Body(...), user=U):
    return svc.update_request(repo, rid, body.get("changes") or {}, body.get("version"), user)


@app.delete("/api/requests/{rid}")
def delete_request(rid: str, user=U):
    """Soft delete: hidden from the app, kept in the database and history."""
    if not repo.get_record("requests", rid):
        raise NotFound("That request")
    repo.soft_delete("requests", rid, user)
    svc.log(repo, [svc._hist(rid, "(deleted)", None, "request deleted", user)], user)
    return {"ok": True}


@app.get("/api/requests/{rid}/history")
def request_history(rid: str, user=U):
    return sorted(repo.list_records("history", {"request_id": rid}), key=lambda h: (h["changed_at"], h["history_id"]), reverse=True)


# ---- materials ----
@app.get("/api/materials")
def list_materials(request_id: str | None = None, user=U):
    return repo.list_records("materials", {"request_id": request_id} if request_id else None)


@app.get("/api/materials/summary")
def materials_summary(request: Request, user=U):
    return svc.material_summary(repo, dict(request.query_params))


@app.post("/api/materials", status_code=201)
def add_material(body: dict = Body(...), user=U):
    return svc.create_material(repo, body, user)


@app.patch("/api/materials/{mid}")
def patch_material(mid: str, body: dict = Body(...), user=U):
    return svc.update_material(repo, mid, body.get("changes") or {}, body.get("version"), user)


@app.delete("/api/materials/{mid}")
def remove_material(mid: str, user=U):
    svc.delete_material(repo, mid, user)
    return {"ok": True}


# ---- site maps & markers ----
@app.get("/api/site-maps")
def list_maps(user=U):
    return repo.list_records("site_maps")


@app.post("/api/site-maps", status_code=201)
async def add_map(name: str = Form(...), notes: str = Form(""), file: UploadFile = File(...), user=U):
    ext = (file.filename or "").lower().rsplit(".", 1)[-1]
    types = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
    if ext not in types:
        raise InvalidData("Please upload a PNG or JPG image of the site plan. For a PDF, export or screenshot the page as an image first.")
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise InvalidData("That image is larger than 20 MB. Please use a smaller export.")
    if not name.strip():
        raise InvalidData("Please give the map a name.")
    doc = repo.create_record("site_maps", {"name": name.strip(), "notes": notes, "filename": "", "content_type": types[ext]}, user)
    fn = f"{doc['site_map_id']}.{ext}"
    (config.UPLOAD_DIR / fn).write_bytes(data)
    return repo.update_record("site_maps", doc["site_map_id"], {"filename": fn}, user)


@app.patch("/api/site-maps/{mid}")
def patch_map(mid: str, body: dict = Body(...), user=U):
    ch = {k: body[k] for k in ("name", "notes") if k in body}
    return repo.update_record("site_maps", mid, ch, user)


@app.delete("/api/site-maps/{mid}")
def delete_map(mid: str, user=U):
    repo.soft_delete("site_maps", mid, user)
    for m in repo.list_records("markers", {"site_map_id": mid}):
        repo.soft_delete("markers", m["marker_id"], user)
    return {"ok": True}


@app.get("/api/site-maps/{mid}/image")
def map_image(mid: str, user=U):
    m = repo.get_record("site_maps", mid)
    path = config.UPLOAD_DIR / (m or {}).get("filename", "x")
    if not m or not m.get("filename") or not path.exists():
        raise NotFound("That map image")
    return FileResponse(path, media_type=m["content_type"], headers={"Content-Security-Policy": "sandbox", "Cache-Control": "no-cache"})


def _marker(data, partial=False):
    out = {}
    for k in ("x", "y", "width", "height"):
        if k in data:
            try:
                out[k] = round(min(max(float(data[k]), 0), 100), 3)
            except (TypeError, ValueError):
                raise InvalidData(f"Marker {k} must be a number.")
    if "shape" in data:
        if data["shape"] not in ("point", "rectangle"):
            raise InvalidData("Marker shape must be 'point' or 'rectangle'.")
        out["shape"] = data["shape"]
    if "state" in data:
        if data["state"] not in MARKER_STATES:
            raise InvalidData("Marker state must be one of: " + ", ".join(MARKER_STATES))
        out["state"] = data["state"]
    return out


@app.get("/api/markers")
def list_markers(site_map_id: str | None = None, user=U):
    return repo.list_records("markers", {"site_map_id": site_map_id} if site_map_id else None)


@app.post("/api/markers", status_code=201)
def add_marker(body: dict = Body(...), user=U):
    if not repo.get_record("requests", body.get("request_id")):
        raise InvalidData("That request does not exist.")
    if not repo.get_record("site_maps", body.get("site_map_id")):
        raise InvalidData("That map does not exist.")
    d = {"width": 6, "height": 4, "shape": "point", "state": "Current", **_marker(body)}
    d.update(request_id=body["request_id"], site_map_id=body["site_map_id"])
    return repo.create_record("markers", d, user)


@app.patch("/api/markers/{mid}")
def patch_marker(mid: str, body: dict = Body(...), user=U):
    return repo.update_record("markers", mid, _marker(body.get("changes") or {}), user)


@app.delete("/api/markers/{mid}")
def delete_marker(mid: str, user=U):
    repo.soft_delete("markers", mid, user)
    return {"ok": True}


# ---- settings / dashboard / demo ----
@app.get("/api/settings")
def settings(user=U):
    return svc.get_settings(repo)


@app.put("/api/settings/{key}")
def put_setting(key: str, body: dict = Body(...), user=U):
    svc.save_setting(repo, key, body.get("values") or [], user)
    return svc.get_settings(repo)


@app.get("/api/dashboard")
def dashboard(user=U):
    return svc.dashboard(repo)


@app.post("/api/demo")
def load_demo(user=U):
    svc.seed_demo(repo, user, config.UPLOAD_DIR)
    return {"ok": True}


@app.delete("/api/demo")
def remove_demo(user=U):
    return {"removed": svc.clear_demo(repo, config.UPLOAD_DIR)}


# ---- export ----
@app.get("/api/export/{collection}")
def export(collection: str, format: str = "csv", user=U):
    cols, rows = svc.export_rows(repo, collection)
    if format == "json":
        return Response(json.dumps(rows, indent=1), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{collection}.json"'})
    return Response(svc.to_csv(cols, rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{collection}.csv"'})


# ---- import ----
@app.post("/api/import/preview")
async def import_preview(file: UploadFile = File(...), sheet: str = Form(""), user=U):
    sheets, headers, body = svc.read_table(await file.read(), file.filename or "", sheet or None)
    show = lambda v: "" if v is None else str(v)
    return {"sheets": sheets, "sheet": sheet or (sheets[0] if sheets else ""), "headers": headers, "total_rows": len(body),
            "rows": [[show(c) for c in r] for _, r in body[:10]], "mapping": svc.suggest_mapping(headers)}


@app.post("/api/import/run")
async def import_run(file: UploadFile = File(...), sheet: str = Form(""), mapping: str = Form(...), dry_run: str = Form("true"), user=U):
    return svc.run_import(repo, user, await file.read(), file.filename or "", sheet or None, json.loads(mapping), dry_run == "true")


# ---- frontend ----
@app.get("/api/{rest:path}", include_in_schema=False)
def api_404(rest: str):
    raise AppError(404, "Unknown API address.")


if (config.FRONTEND_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="frontend")
else:
    @app.get("/", include_in_schema=False)
    def no_frontend():
        return Response("The web page has not been built yet. Run: cd frontend && npm install && npm run build", media_type="text/plain")
