"""In-memory async fake MongoDB helper matching PyMongo 4.x AsyncCollection semantics for tests."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional


class FakeUpdateResult:
    def __init__(self, matched_count: int, modified_count: int, upserted_id: Any = None):
        self.matched_count = matched_count
        self.modified_count = modified_count
        self.upserted_id = upserted_id


class FakeDeleteResult:
    def __init__(self, deleted_count: int):
        self.deleted_count = deleted_count


class FakeCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = docs
        self._idx = 0

    def sort(self, key_or_list, direction: int = 1):
        if isinstance(key_or_list, str):
            pairs = [(key_or_list, direction)]
        else:
            pairs = list(key_or_list)
        for field, dir_val in reversed(pairs):
            self._docs.sort(
                key=lambda d: (d.get(field) is not None, d.get(field)),
                reverse=(dir_val < 0),
            )
        return self

    def skip(self, n: int):
        self._docs = self._docs[n:]
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    def __aiter__(self):
        self._idx = 0
        return self

    async def __anext__(self):
        if self._idx >= len(self._docs):
            raise StopAsyncIteration
        item = deepcopy(self._docs[self._idx])
        self._idx += 1
        return item


def _norm_val(v: Any) -> Any:
    if isinstance(v, datetime) and v.tzinfo is None:
        return v.replace(tzinfo=timezone.utc)
    return v


def _match_field(doc_val: Any, cond: Any) -> bool:
    if not isinstance(cond, dict):
        return _norm_val(doc_val) == _norm_val(cond)

    for op, expected in cond.items():
        if op == "$ne":
            if _norm_val(doc_val) == _norm_val(expected):
                return False
        elif op == "$in":
            if isinstance(doc_val, list):
                if not any(_norm_val(x) in expected for x in doc_val):
                    return False
            elif _norm_val(doc_val) not in expected:
                return False
        elif op == "$nin":
            if _norm_val(doc_val) in expected:
                return False
        elif op == "$gt":
            if doc_val is None or _norm_val(doc_val) <= _norm_val(expected):
                return False
        elif op == "$gte":
            if doc_val is None or _norm_val(doc_val) < _norm_val(expected):
                return False
        elif op == "$lt":
            if doc_val is None or _norm_val(doc_val) >= _norm_val(expected):
                return False
        elif op == "$lte":
            if doc_val is None or _norm_val(doc_val) > _norm_val(expected):
                return False
        elif op == "$exists":
            exists = doc_val is not None
            if bool(expected) != exists:
                return False
        elif op == "$regex":
            flags = re.IGNORECASE if "i" in cond.get("$options", "") else 0
            if doc_val is None or not re.search(expected, str(doc_val), flags):
                return False
        elif op == "$options":
            continue
        else:
            return False
    return True


def _matches(doc: Dict[str, Any], query: Optional[Dict[str, Any]]) -> bool:
    if not query:
        return True
    for k, v in query.items():
        if k == "$and":
            if not all(_matches(doc, sub) for sub in v):
                return False
        elif k == "$or":
            if not any(_matches(doc, sub) for sub in v):
                return False
        else:
            if not _match_field(doc.get(k), v):
                return False
    return True


class FakeAsyncCollection:
    def __init__(self, db: "FakeAsyncDatabase", name: str):
        self._db = db
        self.name = name
        self.docs: List[Dict[str, Any]] = []

    async def count_documents(self, query: Optional[Dict[str, Any]] = None) -> int:
        return sum(1 for d in self.docs if _matches(d, query))

    async def find_one(self, query: Optional[Dict[str, Any]] = None, projection=None, sort=None):
        matches = [deepcopy(d) for d in self.docs if _matches(d, query)]
        if sort:
            for field, dir_val in reversed(sort):
                matches.sort(key=lambda d: (d.get(field) is not None, d.get(field)), reverse=(dir_val < 0))
        return matches[0] if matches else None

    def find(self, query: Optional[Dict[str, Any]] = None, projection=None):
        matches = [deepcopy(d) for d in self.docs if _matches(d, query)]
        return FakeCursor(matches)

    async def insert_one(self, doc: Dict[str, Any]):
        self.docs.append(deepcopy(doc))
        return type("InsertRes", (), {"inserted_id": doc.get("_id")})()

    def _apply_update(self, doc: Dict[str, Any], update: Dict[str, Any], is_insert: bool = False):
        for k, v in update.get("$set", {}).items():
            doc[k] = deepcopy(v)
        if is_insert:
            for k, v in update.get("$setOnInsert", {}).items():
                doc.setdefault(k, deepcopy(v))
        for k in update.get("$unset", {}):
            doc.pop(k, None)

    async def update_one(self, filt: Dict[str, Any], update: Dict[str, Any], upsert: bool = False):
        for d in self.docs:
            if _matches(d, filt):
                self._apply_update(d, update)
                return FakeUpdateResult(1, 1)
        if upsert:
            new_doc = {k: deepcopy(v) for k, v in filt.items() if not k.startswith("$")}
            self._apply_update(new_doc, update, is_insert=True)
            self.docs.append(new_doc)
            return FakeUpdateResult(0, 0, upserted_id=new_doc.get("_id"))
        return FakeUpdateResult(0, 0)

    async def update_many(self, filt: Dict[str, Any], update: Dict[str, Any]):
        count = 0
        for d in self.docs:
            if _matches(d, filt):
                self._apply_update(d, update)
                count += 1
        return FakeUpdateResult(count, count)

    async def find_one_and_update(self, filt: Dict[str, Any], update: Dict[str, Any], return_document: bool = False):
        for d in self.docs:
            if _matches(d, filt):
                before = deepcopy(d)
                self._apply_update(d, update)
                return deepcopy(d) if return_document else before
        return None

    async def delete_one(self, filt: Dict[str, Any]):
        for i, d in enumerate(self.docs):
            if _matches(d, filt):
                self.docs.pop(i)
                return FakeDeleteResult(1)
        return FakeDeleteResult(0)

    async def aggregate(self, pipeline: List[Dict[str, Any]]) -> FakeCursor:
        """Coroutines matching PyMongo 4.x AsyncCollection.aggregate."""
        items = [deepcopy(d) for d in self.docs]
        for stage in pipeline:
            if "$match" in stage:
                items = [d for d in items if _matches(d, stage["$match"])]
            elif "$sort" in stage:
                for field, dir_val in reversed(list(stage["$sort"].items())):
                    items.sort(key=lambda d: (d.get(field) is not None, d.get(field)), reverse=(dir_val < 0))
            elif "$skip" in stage:
                items = items[stage["$skip"]:]
            elif "$limit" in stage:
                items = items[:stage["$limit"]]
            elif "$group" in stage:
                spec = stage["$group"]
                id_expr = spec["_id"]
                groups: Dict[Any, int] = {}
                for d in items:
                    if isinstance(id_expr, str) and id_expr.startswith("$"):
                        gk = d.get(id_expr[1:])
                    elif isinstance(id_expr, dict) and "$ifNull" in id_expr:
                        gk = None
                        for candidate in id_expr["$ifNull"]:
                            val = d.get(candidate[1:]) if isinstance(candidate, str) and candidate.startswith("$") else candidate
                            if val is not None:
                                gk = val
                                break
                    else:
                        gk = id_expr
                    groups[gk] = groups.get(gk, 0) + 1
                items = [{"_id": k, "count": v} for k, v in groups.items()]
            elif "$lookup" in stage:
                lk = stage["$lookup"]
                foreign = self._db[lk["from"]].docs
                for d in items:
                    lv = d.get(lk["localField"])
                    d[lk["as"]] = [deepcopy(f) for f in foreign if f.get(lk["foreignField"]) == lv]
            elif "$unwind" in stage:
                uw = stage["$unwind"]
                path = uw["path"].lstrip("$") if isinstance(uw, dict) else uw.lstrip("$")
                preserve = uw.get("preserveNullAndEmptyArrays", False) if isinstance(uw, dict) else False
                new_items = []
                for d in items:
                    arr = d.get(path) or []
                    if arr:
                        for elem in arr:
                            copy_d = deepcopy(d)
                            copy_d[path] = elem
                            new_items.append(copy_d)
                    elif preserve:
                        copy_d = deepcopy(d)
                        copy_d[path] = None
                        new_items.append(copy_d)
                items = new_items
        return FakeCursor(items)


class FakeAsyncDatabase:
    def __init__(self):
        self._cols: Dict[str, FakeAsyncCollection] = {}
        for name in ("users", "books", "favorites", "purchase_requests", "reports", "audit_logs", "sell_drafts"):
            self._cols[name] = FakeAsyncCollection(self, name)

    def __getitem__(self, name: str) -> FakeAsyncCollection:
        if name not in self._cols:
            self._cols[name] = FakeAsyncCollection(self, name)
        return self._cols[name]

    def __getattr__(self, name: str) -> FakeAsyncCollection:
        return self[name]
