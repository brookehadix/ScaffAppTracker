"""Repository interface. Routes/services NEVER touch a database directly."""
from datetime import datetime, timezone

# collection name -> (id field, id prefix, id width)
COLLECTIONS = {
    "requests": ("request_id", "SCF", 4),
    "materials": ("material_id", "MAT", 5),
    "site_maps": ("site_map_id", "MAP", 3),
    "markers": ("marker_id", "MRK", 5),
    "history": ("history_id", "H", 7),
    "settings": ("key", "", 0),
}


class AppError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message
        super().__init__(message)


class NotFound(AppError):
    def __init__(self, what="Record"):
        super().__init__(404, f"{what} was not found. It may have been removed - please refresh.")


class Conflict(AppError):
    def __init__(self, message="This record was changed by someone else. Please refresh and try again."):
        super().__init__(409, message)


class InvalidData(AppError):
    def __init__(self, message):
        super().__init__(422, message)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class AppRepository:
    """All persistence goes through these methods (any collection in COLLECTIONS)."""

    def list_records(self, collection, filters=None, include_deleted=False): raise NotImplementedError
    def get_record(self, collection, id): raise NotImplementedError
    def create_record(self, collection, data, user): raise NotImplementedError
    def bulk_create(self, collection, rows, user): raise NotImplementedError
    def update_record(self, collection, id, changes, user, expected_version=None): raise NotImplementedError
    def soft_delete(self, collection, id, user): raise NotImplementedError
    def hard_delete(self, collection, id): raise NotImplementedError
    def next_counter(self, name): raise NotImplementedError
    def raise_counter(self, name, at_least): raise NotImplementedError
    def get_meta(self, key): raise NotImplementedError
    def set_meta(self, key, value): raise NotImplementedError

    def new_id(self, collection):
        _, prefix, width = COLLECTIONS[collection]
        return f"{prefix}-{self.next_counter(collection):0{width}d}"

    def _stamp_new(self, collection, data, user):
        id_field = COLLECTIONS[collection][0]
        now = utcnow()
        doc = dict(data)
        if not doc.get(id_field):
            doc[id_field] = self.new_id(collection)
        doc.update(created_at=now, created_by=user["email"], updated_at=now,
                   updated_by=user["email"], version=1, deleted=False)
        return doc

    def _apply_update(self, doc, changes, user, expected_version):
        if expected_version is not None and doc.get("version") != expected_version:
            raise Conflict()
        doc = {**doc, **changes}
        doc.update(updated_at=utcnow(), updated_by=user["email"], version=(doc.get("version") or 0) + 1)
        return doc
