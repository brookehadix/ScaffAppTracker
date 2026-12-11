"""Firestore implementation for company hosting. NOT exercised locally - see MIGRATION_NOTES.md.
Install requirements-hosted.txt and set APP_ENV=hosted, GOOGLE_CLOUD_PROJECT, FIRESTORE_DATABASE."""
from .repository import AppRepository, COLLECTIONS, Conflict, NotFound


class FirestoreAppRepository(AppRepository):
    def __init__(self, project=None, database="(default)"):
        from google.cloud import firestore
        self._fs = firestore
        self.client = firestore.Client(project=project, database=database)

    def _col(self, c):
        return self.client.collection(c)

    def list_records(self, collection, filters=None, include_deleted=False):
        q = self._col(collection)
        for k, v in (filters or {}).items():
            q = q.where(k, "==", v)
        rows = [d.to_dict() for d in q.stream()]
        return rows if include_deleted else [r for r in rows if not r.get("deleted")]

    def get_record(self, collection, id):
        d = self._col(collection).document(str(id)).get()
        doc = d.to_dict() if d.exists else None
        return doc if doc and not doc.get("deleted") else None

    def create_record(self, collection, data, user):
        doc = self._stamp_new(collection, data, user)
        ref = self._col(collection).document(str(doc[COLLECTIONS[collection][0]]))
        try:
            ref.create(doc)
        except Exception as e:  # google.api_core.exceptions.AlreadyExists
            if "exists" in str(e).lower():
                raise Conflict("A record with that ID already exists.")
            raise
        return doc

    def bulk_create(self, collection, rows, user):
        docs = [self._stamp_new(collection, r, user) for r in rows]
        idf = COLLECTIONS[collection][0]
        for i in range(0, len(docs), 400):  # Firestore batch limit is 500
            batch = self.client.batch()
            for d in docs[i:i + 400]:
                batch.set(self._col(collection).document(str(d[idf])), d)
            batch.commit()
        return docs

    def update_record(self, collection, id, changes, user, expected_version=None):
        ref = self._col(collection).document(str(id))

        @self._fs.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            if not snap.exists or snap.to_dict().get("deleted"):
                raise NotFound()
            doc = self._apply_update(snap.to_dict(), changes, user, expected_version)
            tx.set(ref, doc)
            return doc
        return run(self.client.transaction())

    def soft_delete(self, collection, id, user):
        return self.update_record(collection, id, {"deleted": True}, user)

    def hard_delete(self, collection, id):
        self._col(collection).document(str(id)).delete()

    def next_counter(self, name):
        ref = self.client.collection("_counters").document(name)

        @self._fs.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            v = (snap.to_dict() or {}).get("value", 0) + 1 if snap.exists else 1
            tx.set(ref, {"value": v})
            return v
        return run(self.client.transaction())

    def raise_counter(self, name, at_least):
        ref = self.client.collection("_counters").document(name)

        @self._fs.transactional
        def run(tx):
            snap = ref.get(transaction=tx)
            cur = snap.to_dict().get("value", 0) if snap.exists else 0
            tx.set(ref, {"value": max(cur, at_least)})
        run(self.client.transaction())

    def get_meta(self, key):
        d = self.client.collection("_meta").document(key).get()
        return d.to_dict().get("value") if d.exists else None

    def set_meta(self, key, value):
        self.client.collection("_meta").document(key).set({"value": value})
