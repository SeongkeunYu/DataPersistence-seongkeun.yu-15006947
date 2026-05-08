import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Generic, Type, TypeVar

from pydantic import ValidationError as PydanticValidationError

from models.pydantic_model import PydanticBaseModel
from .base_repository import BaseRepository, StorageError, ValidationError

T = TypeVar("T", bound=PydanticBaseModel)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PydanticRepository(BaseRepository, Generic[T]):
    """pydantic 모델을 JSON 파일로 영속화하는 레포지토리."""

    def __init__(self, model_cls: Type[T], collection: str, storage_dir: str = "data"):
        self._model_cls = model_cls
        self._path = Path(storage_dir) / f"{collection}.json"
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public CRUD
    # ------------------------------------------------------------------

    def create(self, data: dict) -> dict:
        self._guard_system_fields(data)
        try:
            record_data = {
                **data,
                "id": str(uuid.uuid4()),
                "created_at": _now_iso(),
                "updated_at": _now_iso(),
            }
            # pydantic 유효성 검사 — 타입 오류·필수 필드 누락은 여기서 잡힘
            instance = self._model_cls.model_validate(record_data)
        except PydanticValidationError as e:
            raise ValidationError(self._format_pydantic_error(e)) from e

        with self._lock:
            records = self._load_raw()
            records.append(instance.to_record())
            self._save_raw(records)
        return instance.to_record()

    def find_by_id(self, record_id: str) -> dict | None:
        with self._lock:
            records = self._load_raw()
        return next((r for r in records if r.get("id") == record_id), None)

    def find_all(self) -> list[dict]:
        with self._lock:
            return self._load_raw()

    def find_by(self, **kwargs) -> list[dict]:
        with self._lock:
            records = self._load_raw()
        return [
            r for r in records
            if all(str(r.get(k)) == str(v) for k, v in kwargs.items())
        ]

    def update(self, record_id: str, data: dict) -> dict | None:
        self._guard_system_fields(data, allow_updated_at=True)
        with self._lock:
            records = self._load_raw()
            for record in records:
                if record.get("id") == record_id:
                    merged = {**record, **{k: v for k, v in data.items() if k not in ("id", "created_at")}}
                    merged["updated_at"] = _now_iso()
                    try:
                        instance = self._model_cls.model_validate(merged)
                    except PydanticValidationError as e:
                        raise ValidationError(self._format_pydantic_error(e)) from e
                    record.clear()
                    record.update(instance.to_record())
                    self._save_raw(records)
                    return instance.to_record()
        return None

    def delete(self, record_id: str) -> bool:
        with self._lock:
            records = self._load_raw()
            filtered = [r for r in records if r.get("id") != record_id]
            if len(filtered) == len(records):
                return False
            self._save_raw(filtered)
        return True

    def json_schema(self) -> dict:
        """pydantic이 자동 생성하는 JSON Schema를 반환한다."""
        return self._model_cls.model_json_schema()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_raw(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            with open(self._path, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError as e:
            raise StorageError(f"JSON 파일 파싱 오류 ({self._path}): {e}") from e

    def _save_raw(self, records: list[dict]) -> None:
        tmp_path = self._path.with_suffix(".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self._path)
        except OSError as e:
            tmp_path.unlink(missing_ok=True)
            raise StorageError(f"파일 저장 오류 ({self._path}): {e}") from e

    def _guard_system_fields(self, data: dict, allow_updated_at: bool = False) -> None:
        blocked = {"id", "created_at"} | (set() if allow_updated_at else {"updated_at"})
        found = blocked & data.keys()
        if found:
            raise ValidationError(f"{sorted(found)} 필드는 시스템이 자동으로 관리합니다.")

    @staticmethod
    def _format_pydantic_error(e: PydanticValidationError) -> str:
        lines = [f"유효성 검사 실패 ({e.error_count()}건):"]
        for err in e.errors():
            loc = " → ".join(str(l) for l in err["loc"])
            lines.append(f"  [{loc}] {err['msg']} (입력값: {err.get('input')})")
        return "\n".join(lines)
