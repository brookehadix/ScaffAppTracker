import json, sqlite3, threading
from pathlib import Path
from .repository import AppRepository, COLLECTIONS, Conflict, NotFound


class SQLiteAppRepository(AppRepository):
    """Each collection is a table of JSON documents (mirrors Firestore's model)."""

    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        for c in COLLECTIONS:
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {c} (id TEXT PRIMARY KEY, deleted INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        self.db.commit()

    def _put(self, c, doc, insert=False):
        idf = COLLECTIONS[c][0]
        verb = "INSERT" if insert else "INSERT OR REPLACE"
        self.db.execute(f"{verb} INTO {c} (id, deleted, data) VALUES (?,?,?)",
                        (str(doc[idf]), 1 if doc.get("deleted") else 0, json.dumps(doc)))

    def _get(self, c, id):
        r = self.db.execute(f"SELECT data FROM {c} WHERE id=?", (str(id),)).fetchone()
        return json.loads(r[0]) if r else None

    def list_records(self, collection, filters=None, include_deleted=False):
        sql = f"SELECT data FROM {collection}" + ("" if include_deleted else " WHERE deleted=0")
        with self.lock:
            rows = [json.loads(r[0]) for r in self.db.execute(sql)]
        if filters:
            rows = [r for r in rows if all(r.get(k) == v for k, v in filters.items())]
        return rows

    def get_record(self, collection, id):
        with self.lock:
            d = self._get(collection, id)
        return d if d and not d.get("deleted") else None

    def create_record(self, collection, data, user):
        with self.lock:
            doc = self._stamp_new(collection, data, user)
            if self._get(collection, doc[COLLECTIONS[collection][0]]):
                raise Conflict("A record with that ID already exists.")
            self._put(collection, doc, insert=True)
            self.db.commit()
        return doc

    def bulk_create(self, collection, rows, user):
        with self.lock:
            try:
                docs = [self._stamp_new(collection, r, user) for r in rows]
                for d in docs:
                    self._put(collection, d, insert=True)
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise
        return docs

    def update_record(self, collection, id, changes, user, expected_version=None):
        with self.lock:
            doc = self._get(collection, id)
            if not doc or doc.get("deleted"):
                raise NotFound()
            doc = self._apply_update(doc, changes, user, expected_version)
            self._put(collection, doc)
            self.db.commit()
        return doc

    def soft_delete(self, collection, id, user):
        return self.update_record(collection, id, {"deleted": True}, user)

    def hard_delete(self, collection, id):
        with self.lock:
            self.db.execute(f"DELETE FROM {collection} WHERE id=?", (str(id),))
            self.db.commit()

    def next_counter(self, name):
        with self.lock:
            self.db.execute("INSERT INTO counters (name,value) VALUES (?,1) ON CONFLICT(name) DO UPDATE SET value=value+1", (name,))
            v = self.db.execute("SELECT value FROM counters WHERE name=?", (name,)).fetchone()[0]
            self.db.commit()
        return v

    def raise_counter(self, name, at_least):
        with self.lock:
            self.db.execute("INSERT INTO counters (name,value) VALUES (?,?) ON CONFLICT(name) DO UPDATE SET value=MAX(value,excluded.value)", (name, at_least))
            self.db.commit()

    def get_meta(self, key):
        with self.lock:
            r = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r[0] if r else None

    def set_meta(self, key, value):
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO meta (key,value) VALUES (?,?)", (key, value))
            self.db.commit()
