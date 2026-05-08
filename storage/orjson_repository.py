import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import orjson

from .base_repository import BaseRepository, StorageError, ValidationError


def _now() -> datetime:
    return datetime.now(timezone.utc)


class OrjsonRepository(BaseRepository):
    """orjson을 사용하는 JSON 파일 기반 레포지토리.

    표준 json 대비 차이점:
    - orjson.dumps()는 bytes를 반환 → 파일 쓰기 시 'wb' 모드 사용
    - datetime / UUID 객체를 직접 직렬화 (isoformat() / str() 불필요)
    - OPT_INDENT_2 옵션으로 사람이 읽기 좋은 포맷 유지
    """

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
            "id": uuid.uuid4(),          # str 변환 없이 UUID 객체 그대로
            **data,
            "created_at": _now(),        # str 변환 없이 datetime 객체 그대로
            "updated_at": _now(),
        }
        with self._lock:
            records = self._load()
            records.append(record)
            self._save(records)
        # 반환 시 JSON 왕복으로 str 타입으로 정규화
        return self._normalize(record)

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
                    record["updated_at"] = _now()
                    self._save(records)
                    return self._normalize(record)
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
            # orjson.loads()는 bytes / str / memoryview 모두 허용
            return orjson.loads(self._path.read_bytes())
        except orjson.JSONDecodeError as e:
            raise StorageError(f"JSON 파일 파싱 오류 ({self._path}): {e}") from e

    def _save(self, records: list[Any]) -> None:
        # orjson.dumps()는 bytes 반환
        # OPT_INDENT_2: 들여쓰기 2칸 (사람이 읽기 좋은 포맷)
        # OPT_NON_STR_KEYS: uuid 등 비문자열 키 허용
        data_bytes = orjson.dumps(
            records,
            option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS,
        )
        tmp_path = self._path.with_suffix(".tmp")
        try:
            tmp_path.write_bytes(data_bytes)   # 'wb' 모드에 해당
            os.replace(tmp_path, self._path)
        except OSError as e:
            tmp_path.unlink(missing_ok=True)
            raise StorageError(f"파일 저장 오류 ({self._path}): {e}") from e

    def _normalize(self, record: dict) -> dict:
        """UUID·datetime 객체를 JSON 왕복으로 str로 정규화한다."""
        return orjson.loads(orjson.dumps(record))

    def _validate(self, data: dict) -> None:
        if not isinstance(data, dict):
            raise ValidationError("data는 dict 타입이어야 합니다.")
        if not data:
            raise ValidationError("data가 비어 있습니다.")
        for key in ("id", "created_at", "updated_at"):
            if key in data:
                raise ValidationError(f"'{key}' 필드는 시스템이 자동으로 관리합니다.")
