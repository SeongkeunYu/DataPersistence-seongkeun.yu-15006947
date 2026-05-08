import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .base_repository import BaseRepository, StorageError, ValidationError


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class JsonRepository(BaseRepository):
    def __init__(self, collection: str, storage_dir: str = "data"):
        self._path = Path(storage_dir) / f"{collection}.json"
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public CRUD
    # ------------------------------------------------------------------

    def create(self, data: dict) -> dict:
        self._validate(data)
        record = {
            "id": str(uuid.uuid4()),
            **data,
            "created_at": _now_iso(),
            "updated_at": _now_iso(),
        }
        with self._lock:
            records = self._load()
            records.append(record)
            self._save(records)
        return record

    def find_by_id(self, record_id: str) -> dict | None:
        with self._lock:
            records = self._load()
        return next((r for r in records if r.get("id") == record_id), None)

    def find_all(self) -> list[dict]:
        with self._lock:
            return self._load()

    def find_by(self, **kwargs) -> list[dict]:
        with self._lock:
            records = self._load()
        return [
            r for r in records
            if all(r.get(k) == v for k, v in kwargs.items())
        ]

    def update(self, record_id: str, data: dict) -> dict | None:
        with self._lock:
            records = self._load()
            for record in records:
                if record.get("id") == record_id:
                    record.update({k: v for k, v in data.items() if k not in ("id", "created_at")})
                    record["updated_at"] = _now_iso()
                    self._save(records)
                    return record
        return None

    def delete(self, record_id: str) -> bool:
        with self._lock:
            records = self._load()
            filtered = [r for r in records if r.get("id") != record_id]
            if len(filtered) == len(records):
                return False
            self._save(filtered)
        return True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            with open(self._path, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise StorageError(f"JSON 파일 파싱 오류 ({self._path}): {e}") from e

    def _save(self, records: list[dict]) -> None:
        # 원자적 쓰기: 임시 파일에 먼저 저장 후 원본으로 교체
        tmp_path = self._path.with_suffix(".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except OSError as e:
            tmp_path.unlink(missing_ok=True)
            raise StorageError(f"파일 저장 오류 ({self._path}): {e}") from e

    def _validate(self, data: dict) -> None:
        if not isinstance(data, dict):
            raise ValidationError("data는 dict 타입이어야 합니다.")
        if not data:
            raise ValidationError("data가 비어 있습니다.")
        for key in ("id", "created_at", "updated_at"):
            if key in data:
                raise ValidationError(f"'{key}' 필드는 시스템이 자동으로 관리합니다.")
