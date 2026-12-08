"""
Attachment storage.

Local runs: files go to data/uploads/.
GCP Rapid Prototype platform: ADC gives access to a GCS bucket (no keys in code).
"""
import os
import re
import time
import urllib.request
import uuid

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP = "scaffoldmgmt"
BUCKET_VARS  = ("GCS_BUCKET", "STORAGE_BUCKET", "BUCKET_NAME", "RAP_GCS_BUCKET", "RAP_STORAGE_BUCKET", "GCP_BUCKET")
PROJECT_VARS = ("GCP_PROJECT_ID", "GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT", "GCP_PROJECT", "PROJECT_ID")

STATUS = {"backend": "local", "persistent": False, "bucket": None, "bucket_source": None, "prefix": None,
          "project": None, "service_account": None, "error": None, "tried": []}


def err_code(e):
    return getattr(e, "code", None)


def short_err(e):
    return f"{type(e).__name__} {err_code(e) or ''}: {str(e)[:200]}"


class LocalStorage:
    def __init__(self, root):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def save(self, request_id, filename, data: bytes, content_type=None) -> str:
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)[-80:] or "file"
        key  = f"{request_id}/{uuid.uuid4().hex[:10]}_{safe}"
        path = os.path.join(self.root, *key.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return key

    def load(self, key) -> bytes:
        with open(self._path(key), "rb") as f:
            return f.read()

    def delete(self, key):
        try:
            os.remove(self._path(key))
        except FileNotFoundError:
            pass

    def _path(self, key):
        p = os.path.normpath(os.path.join(self.root, *key.split("/")))
        if not p.startswith(os.path.normpath(self.root)):
            raise ValueError("bad key")
        return p

    def save_part(self, upload_id, index, data):
        path = self._path(f"_uploads/{upload_id}/{index:04d}")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def take_parts(self, upload_id, count):
        keys    = [f"_uploads/{upload_id}/{i:04d}" for i in range(count)]
        missing = [k for k in keys if not os.path.isfile(self._path(k))]
        if missing:
            raise ValueError(f"Upload incomplete: {len(missing)} of {count} pieces missing.")
        data = b"".join(self.load(k) for k in keys)
        for k in keys:
            self.delete(k)
        return data


class GCSStorage:
    def __init__(self, bucket, prefix=""):
        self.bucket = bucket
        self.prefix = prefix

    def save(self, request_id, filename, data, content_type=None):
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", filename)[-80:] or "file"
        key  = f"{self.prefix}attachments/{request_id}/{uuid.uuid4().hex[:10]}_{safe}"
        self.bucket.blob(key).upload_from_string(data, content_type=content_type, timeout=120)
        return key

    def load(self, key):
        return self.bucket.blob(key).download_as_bytes(timeout=60)

    def delete(self, key):
        try:
            self.bucket.blob(key).delete(timeout=30)
        except Exception as e:
            print(f"storage: could not delete {key}: {short_err(e)}")

    def save_part(self, upload_id, index, data):
        self.bucket.blob(f"{self.prefix}uploads/{upload_id}/{index:04d}").upload_from_string(
            data, content_type="application/octet-stream", timeout=60)

    def take_parts(self, upload_id, count):
        keys   = [f"{self.prefix}uploads/{upload_id}/{i:04d}" for i in range(count)]
        chunks = []
        for k in keys:
            try:
                chunks.append(self.bucket.blob(k).download_as_bytes(timeout=60))
            except Exception as e:
                if err_code(e) == 404:
                    raise ValueError("Upload incomplete: a piece is missing. Please try again.")
                raise
        for k in keys:
            self.delete(k)
        return b"".join(chunks)


def _metadata(path):
    try:
        req = urllib.request.Request("http://metadata.google.internal/computeMetadata/v1/" + path,
                                     headers={"Metadata-Flavor": "Google"})
        return urllib.request.urlopen(req, timeout=2).read().decode().strip()
    except Exception:
        return None


def _env_first(names):
    for n in names:
        if os.environ.get(n):
            return n, os.environ[n]
    return None, None


def _clean_bucket(v):
    v = v.strip()
    return (v[5:] if v.startswith("gs://") else v).strip("/").split("/")[0]


def _bucket_candidates(project):
    name, val = _env_first(BUCKET_VARS)
    if val:
        return [(_clean_bucket(val), name)]
    others = [(_clean_bucket(v), k) for k, v in sorted(os.environ.items()) if "BUCKET" in k.upper() and v.strip()]
    if others:
        return others
    guesses = [f"cdb-{APP}", APP, f"rp-cdb-{APP}", f"cdb-{APP}-storage", f"{APP}-storage"]
    if project:
        guesses = [project, f"{project}-storage", f"{project}-{APP}", f"{project}-bucket"] + guesses
    return [(g, "guess") for g in guesses]


def _prefix_candidates():
    env   = os.environ.get("STORAGE_FOLDER") or os.environ.get("STORAGE_PREFIX")
    first = [env.strip("/") + "/" if env.strip("/") else ""] if env is not None else []
    return first + [f"{APP}/", f"cdb-{APP}/", f"cdb/{APP}/", f"prototypes/{APP}/", f"apps/{APP}/", ""]


def connect_gcs():
    from google.cloud import storage

    _, project = _env_first(PROJECT_VARS)
    project = project or _metadata("project/project-id")
    STATUS.update(project=project, service_account=_metadata("instance/service-accounts/default/email"))
    client = storage.Client(project=project) if project else storage.Client()
    tried  = STATUS["tried"] = []
    for bname, source in _bucket_candidates(project):
        bucket = client.bucket(bname)
        for prefix in _prefix_candidates():
            blob = bucket.blob(f"{prefix}.write-check")
            try:
                blob.upload_from_string(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                        content_type="text/plain", timeout=15)
            except Exception as e:
                tried.append({"bucket": bname, "prefix": prefix, "error": short_err(e)})
                if err_code(e) == 404:
                    break
                continue
            try:
                blob.download_as_bytes(timeout=15)
            except Exception as e:
                tried.append({"bucket": bname, "prefix": prefix, "error": "wrote but could not read back: " + short_err(e)})
                continue
            STATUS.update(backend="gcs", persistent=True, bucket=bname, bucket_source=source, prefix=prefix)
            return bucket, prefix
    STATUS["error"] = "No writable Cloud Storage bucket/prefix found"
    return None, None


_STORE = None


def get_storage():
    global _STORE
    if _STORE is not None:
        return _STORE
    bucket = prefix = None
    mode   = os.environ.get("STORAGE_BACKEND", "").lower()
    if mode != "local" and (mode == "gcs" or _env_first(BUCKET_VARS)[1] or os.environ.get("K_SERVICE")
                            or _metadata("project/project-id")):
        try:
            bucket, prefix = connect_gcs()
        except Exception as e:
            STATUS["error"] = "Cloud Storage setup failed: " + short_err(e)
        if STATUS["error"]:
            print("storage:", STATUS["error"], STATUS["tried"])
    _STORE = GCSStorage(bucket, prefix) if bucket else \
        LocalStorage(os.environ.get("UPLOAD_DIR", os.path.join(BASE_DIR, "data", "uploads")))
    return _STORE
