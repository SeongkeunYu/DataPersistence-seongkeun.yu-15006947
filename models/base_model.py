from dataclasses import dataclass, field, asdict
from typing import ClassVar


@dataclass
class BaseModel:
    REQUIRED_FIELDS: ClassVar[list[str]] = []

    def to_dict(self) -> dict:
        return asdict(self)

    def validate(self) -> None:
        data = self.to_dict()
        missing = [f for f in self.REQUIRED_FIELDS if not data.get(f)]
        if missing:
            raise ValueError(f"필수 필드 누락: {missing}")

    @classmethod
    def from_dict(cls, data: dict):
        field_names = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in field_names})
