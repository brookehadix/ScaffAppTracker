"""
Keeps the SQLite database in Cloud Storage so scaffold records survive container restarts.
Identical pattern to the PRS Decision Log — only the blob name differs.
"""
import os
import threading
import time

import db
from storage import err_code, short_err


class Conflict(Exception):
    pass


class Busy(Exception):
    pass


class DBSync:
    def __init__(self, bucket=None, prefix=""):
        self.lock       = threading.RLock()
        self.bucket     = bucket
        self.enabled    = bucket is not None
        self.blob_name  = f"{prefix}data/scaffold_mgmt.db"
        self.gen        = None
        self.checked    = 0.0
        self.last_error = None
        self.last_push  = None
        self.busy_since = None
        self.last_write_s = None
        self.recent_errors = []

    def note_error(self, msg):
        self.recent_errors = (self.recent_errors + [f"{time.strftime('%H:%M:%SZ', time.gmtime())} {msg[:240]}"])[-8:]

    def _remote_gen(self):
        blob = self.bucket.blob(self.blob_name)
        try:
            blob.reload(timeout=10)
        except Exception as e:
            if err_code(e) == 404:
                return 0
            raise
        return blob.generation

    def refresh(self, force=False):
        if not self.enabled:
            return
        if not force and time.time() - self.checked < 1:
            return
        if not self.lock.acquire(timeout=30 if force else 2):
            raise Busy()
        try:
            self._refresh()
        finally:
            self.lock.release()

    def _refresh(self):
        for _ in range(3):
            gen = self._remote_gen()
            if gen == self.gen or gen == 0:
                self.gen = gen
                break
            tmp = db.DB_PATH + ".download"
            os.makedirs(os.path.dirname(db.DB_PATH), exist_ok=True)
            try:
                self.bucket.blob(self.blob_name).download_to_filename(tmp, if_generation_match=gen, timeout=60)
            except Exception as e:
                if err_code(e) == 412:
                    continue
                raise
            os.replace(tmp, db.DB_PATH)
            self.gen = gen
            break
        self.checked = time.time()
        if self.last_error and self.last_error.startswith("download"):
            self.last_error = None

    def push(self):
        if not self.enabled:
            return
        with self.lock:
            blob = self.bucket.blob(self.blob_name)
            try:
                blob.upload_from_filename(db.DB_PATH, content_type="application/x-sqlite3",
                                          if_generation_match=self.gen or 0, timeout=120)
            except Exception as e:
                self.checked = 0
                if err_code(e) == 412:
                    self.gen = None
                    raise Conflict("Someone else saved at the same moment. Refresh and try again.")
                self.last_error = "upload failed: " + short_err(e)
                raise
            self.gen       = blob.generation
            self.checked   = time.time()
            self.last_push = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self.last_error = None

    def info(self):
        return {
            "enabled": self.enabled, "object": self.blob_name if self.enabled else None,
            "generation": self.gen, "last_push": self.last_push, "last_error": self.last_error,
            "save_in_progress_s": round(time.time() - self.busy_since, 1) if self.busy_since else None,
            "last_save_took_s": self.last_write_s, "recent_errors": self.recent_errors,
        }
