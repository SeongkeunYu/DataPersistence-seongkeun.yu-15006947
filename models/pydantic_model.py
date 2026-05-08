from datetime import datetime, timezone
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PydanticBaseModel(BaseModel):
    model_config = ConfigDict(
        # 정의되지 않은 필드는 무시 (from_dict 시 알 수 없는 키 허용)
        extra="ignore",
        # str → int 등 타입 강제 변환 허용
        coerce_numbers_to_str=False,
        validate_assignment=True,
    )

    id: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def _block_system_fields_on_create(cls, values: Any) -> Any:
        # dict가 아닌 입력(이미 모델 인스턴스 등)은 통과
        if not isinstance(values, dict):
            return values
        # id/created_at/updated_at 가 외부에서 None이 아닌 값으로 들어올 때만 차단
        # (JsonRepository 내부에서 채워 넣을 때는 허용해야 하므로
        #  실제 차단은 Repository 레이어에서 담당하고, 모델은 수용)
        return values

    def to_record(self) -> dict:
        return self.model_dump(mode="json")

    @classmethod
    def from_record(cls, data: dict):
        return cls.model_validate(data)
