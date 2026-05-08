from abc import ABC, abstractmethod


class StorageError(Exception):
    pass


class ValidationError(Exception):
    pass


class BaseRepository(ABC):
    @abstractmethod
    def create(self, data: dict) -> dict:
        """새 레코드를 저장하고 id가 포함된 레코드를 반환한다."""

    @abstractmethod
    def find_by_id(self, record_id: str) -> dict | None:
        """id로 단건 조회한다. 없으면 None을 반환한다."""

    @abstractmethod
    def find_all(self) -> list[dict]:
        """전체 레코드 목록을 반환한다."""

    @abstractmethod
    def find_by(self, **kwargs) -> list[dict]:
        """지정한 필드·값 조건과 일치하는 레코드 목록을 반환한다."""

    @abstractmethod
    def update(self, record_id: str, data: dict) -> dict | None:
        """id로 대상 레코드의 지정 필드를 갱신한다. 없으면 None을 반환한다."""

    @abstractmethod
    def delete(self, record_id: str) -> bool:
        """id로 대상 레코드를 삭제한다. 성공 여부를 반환한다."""
