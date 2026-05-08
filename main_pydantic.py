"""
pydantic 기반 데이터 영속성 처리 PoC
표준 라이브러리 방식(main.py)과 비교하여 pydantic이 추가로 제공하는 기능을 검증한다.
  - 런타임 타입 강제 변환 및 검사
  - 필드 단위 커스텀 validator
  - JSON Schema 자동 생성
  - 상세한 ValidationError 메시지
"""
import json
from typing import Annotated

from pydantic import EmailStr, Field, field_validator, model_validator

from models.pydantic_model import PydanticBaseModel
from storage.pydantic_repository import PydanticRepository
from storage.base_repository import ValidationError, StorageError


# ------------------------------------------------------------------
# 도메인 모델 정의 (pydantic)
# ------------------------------------------------------------------

class UserModel(PydanticBaseModel):
    name: str = Field(..., min_length=1, max_length=50, description="사용자 이름")
    email: str = Field(..., description="이메일 주소")
    age: int = Field(..., ge=0, le=150, description="나이")

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("올바른 이메일 형식이 아닙니다.")
        return v.lower()

    @field_validator("name")
    @classmethod
    def validate_name_no_special_chars(cls, v: str) -> str:
        forbidden = set("!@#$%^&*()")
        if forbidden & set(v):
            raise ValueError(f"이름에 특수문자를 사용할 수 없습니다: {forbidden & set(v)}")
        return v.strip()


class ProductModel(PydanticBaseModel):
    name: str = Field(..., min_length=1, description="상품명")
    price: float = Field(..., gt=0, description="가격 (0 초과)")
    stock: int = Field(default=0, ge=0, description="재고 수량")

    @model_validator(mode="after")
    def validate_stock_consistency(self) -> "ProductModel":
        if self.stock > 0 and self.price <= 0:
            raise ValueError("재고가 있는 상품의 가격은 0보다 커야 합니다.")
        return self


# ------------------------------------------------------------------
# 출력 헬퍼
# ------------------------------------------------------------------

def section(title: str) -> None:
    print(f"\n{'=' * 55}")
    print(f"  {title}")
    print('=' * 55)


def show(label: str, data) -> None:
    print(f"[{label}]")
    print(json.dumps(data, ensure_ascii=False, indent=2) if data is not None else "  None")


# ------------------------------------------------------------------
# PoC 시나리오
# ------------------------------------------------------------------

def run_basic_crud(storage_dir: str) -> None:
    section("기본 CRUD 시나리오 (UserModel)")
    repo: PydanticRepository[UserModel] = PydanticRepository(
        UserModel, collection="p_users", storage_dir=storage_dir
    )

    u1 = repo.create({"name": "홍길동", "email": "Hong@Example.COM", "age": 30})
    u2 = repo.create({"name": "김철수", "email": "kim@example.com", "age": 25})
    show("Create: 홍길동 (email이 소문자로 정규화됨)", u1)

    show("find_by_id", repo.find_by_id(u1["id"]))
    show("find_all", repo.find_all())
    show("find_by(name=홍길동)", repo.find_by(name="홍길동"))

    updated = repo.update(u1["id"], {"age": 31})
    show("update(age=31)", updated)

    print(f"\n[delete 김철수] → {repo.delete(u2['id'])}")
    show("삭제 후 전체", repo.find_all())


def run_type_coercion(storage_dir: str) -> None:
    section("타입 강제 변환 (pydantic 자동 처리)")
    repo: PydanticRepository[UserModel] = PydanticRepository(
        UserModel, collection="p_users", storage_dir=storage_dir
    )

    # age를 문자열로 넘겨도 pydantic이 int로 변환
    record = repo.create({"name": "타입테스트", "email": "type@example.com", "age": "28"})
    print(f"  age 입력값: '28' (str)  →  저장값: {record['age']} ({type(record['age']).__name__})")


def run_validation_errors(storage_dir: str) -> None:
    section("pydantic 유효성 검사 - 상세 오류 메시지")
    repo: PydanticRepository[UserModel] = PydanticRepository(
        UserModel, collection="p_users", storage_dir=storage_dir
    )

    cases = [
        ("이름 빈 문자열",      {"name": "",          "email": "a@b.com",  "age": 20}),
        ("이름 50자 초과",      {"name": "가" * 51,   "email": "a@b.com",  "age": 20}),
        ("이메일 형식 오류",    {"name": "테스트",    "email": "notanemail","age": 20}),
        ("나이 음수",           {"name": "테스트",    "email": "a@b.com",  "age": -1}),
        ("나이 150 초과",       {"name": "테스트",    "email": "a@b.com",  "age": 200}),
        ("이름 특수문자",       {"name": "홍!길동",   "email": "a@b.com",  "age": 20}),
        ("여러 오류 동시",      {"name": "",          "email": "bad",      "age": -5}),
    ]

    for label, data in cases:
        try:
            repo.create(data)
        except ValidationError as e:
            print(f"\n  ▶ {label}")
            print(f"  {e}")


def run_json_schema(storage_dir: str) -> None:
    section("JSON Schema 자동 생성 (표준 라이브러리로는 불가)")
    repo_user = PydanticRepository(UserModel, collection="p_users", storage_dir=storage_dir)
    repo_product = PydanticRepository(ProductModel, collection="p_products", storage_dir=storage_dir)

    print("\n  [UserModel JSON Schema]")
    print(json.dumps(repo_user.json_schema(), ensure_ascii=False, indent=2))

    print("\n  [ProductModel JSON Schema]")
    print(json.dumps(repo_product.json_schema(), ensure_ascii=False, indent=2))


def run_product_scenario(storage_dir: str) -> None:
    section("Product 도메인 + model_validator (모델 간 필드 교차 검증)")
    repo: PydanticRepository[ProductModel] = PydanticRepository(
        ProductModel, collection="p_products", storage_dir=storage_dir
    )

    p1 = repo.create({"name": "노트북", "price": 1_500_000.0, "stock": 10})
    show("Create: 노트북", p1)

    # price가 0 이하면 ValidationError
    try:
        repo.create({"name": "이상한상품", "price": -100.0, "stock": 5})
    except ValidationError as e:
        print(f"\n  ▶ 가격 음수 오류\n  {e}")


def run_error_edge_cases(storage_dir: str) -> None:
    section("엣지 케이스 — 존재하지 않는 ID / 시스템 필드 보호")
    repo: PydanticRepository[UserModel] = PydanticRepository(
        UserModel, collection="p_users", storage_dir=storage_dir
    )

    print(f"[존재하지 않는 ID 조회] → {repo.find_by_id('ghost-id')}")
    print(f"[존재하지 않는 ID 수정] → {repo.update('ghost-id', {'age': 99})}")
    print(f"[존재하지 않는 ID 삭제] → {repo.delete('ghost-id')}")

    try:
        repo.create({"id": "hack", "name": "침입자", "email": "a@b.com", "age": 1})
    except ValidationError as e:
        print(f"[시스템 필드 직접 지정] → {e}")


# ------------------------------------------------------------------
# 진입점
# ------------------------------------------------------------------

if __name__ == "__main__":
    STORAGE_DIR = "data"

    run_basic_crud(STORAGE_DIR)
    run_type_coercion(STORAGE_DIR)
    run_validation_errors(STORAGE_DIR)
    run_product_scenario(STORAGE_DIR)
    run_error_edge_cases(STORAGE_DIR)
    run_json_schema(STORAGE_DIR)

    print("\n\n[pydantic PoC 완료] 모든 시나리오 정상 실행")
