"""
데이터 영속성 처리 라이브러리 PoC
- User, Product 두 가지 도메인으로 CRUD 전 시나리오를 검증한다.
"""
import json
from dataclasses import dataclass
from pathlib import Path

from models.base_model import BaseModel
from storage.json_repository import JsonRepository
from storage.base_repository import ValidationError, StorageError


# ------------------------------------------------------------------
# 도메인 모델 정의
# ------------------------------------------------------------------

@dataclass
class User(BaseModel):
    name: str = ""
    email: str = ""
    age: int = 0
    REQUIRED_FIELDS = ["name", "email"]


@dataclass
class Product(BaseModel):
    name: str = ""
    price: float = 0.0
    stock: int = 0
    REQUIRED_FIELDS = ["name", "price"]


# ------------------------------------------------------------------
# 출력 헬퍼
# ------------------------------------------------------------------

def section(title: str) -> None:
    print(f"\n{'=' * 50}")
    print(f"  {title}")
    print('=' * 50)


def show(label: str, data) -> None:
    print(f"[{label}]")
    print(json.dumps(data, ensure_ascii=False, indent=2) if data is not None else "  None")


# ------------------------------------------------------------------
# PoC 시나리오
# ------------------------------------------------------------------

def run_user_scenario(storage_dir: str) -> None:
    section("User 도메인 CRUD 시나리오")
    repo = JsonRepository(collection="users", storage_dir=storage_dir)

    # F-01 Create
    u1 = repo.create({"name": "홍길동", "email": "hong@example.com", "age": 30})
    u2 = repo.create({"name": "김철수", "email": "kim@example.com", "age": 25})
    u3 = repo.create({"name": "홍길동", "email": "hong2@example.com", "age": 35})
    show("F-01 Create: 홍길동", u1)

    # F-02 Read (단건)
    found = repo.find_by_id(u1["id"])
    show("F-02 Read 단건", found)

    # F-03 Read (목록)
    all_users = repo.find_all()
    show("F-03 Read 목록 (전체)", all_users)

    # F-04 Read (필터)
    filtered = repo.find_by(name="홍길동")
    show("F-04 Read 필터 (name=홍길동)", filtered)

    # F-05 Update
    updated = repo.update(u1["id"], {"email": "new_hong@example.com", "age": 31})
    show("F-05 Update (email, age 변경)", updated)

    # F-06 Delete
    deleted = repo.delete(u2["id"])
    print(f"\n[F-06 Delete: 김철수] → {deleted}")
    show("삭제 후 전체 목록", repo.find_all())


def run_product_scenario(storage_dir: str) -> None:
    section("Product 도메인 CRUD 시나리오 (확장성 검증)")
    repo = JsonRepository(collection="products", storage_dir=storage_dir)

    p1 = repo.create({"name": "노트북", "price": 1_500_000.0, "stock": 10})
    p2 = repo.create({"name": "마우스", "price": 30_000.0, "stock": 50})
    show("F-01 Create: 노트북", p1)

    repo.update(p1["id"], {"stock": 8})
    show("F-05 Update: 재고 감소", repo.find_by_id(p1["id"]))

    repo.delete(p2["id"])
    show("F-06 Delete 후 전체 목록", repo.find_all())


def run_error_scenario(storage_dir: str) -> None:
    section("오류 처리 시나리오")
    repo = JsonRepository(collection="users", storage_dir=storage_dir)

    # 존재하지 않는 ID 조회
    result = repo.find_by_id("non-existent-id")
    print(f"[존재하지 않는 ID 조회] → {result}")

    # 존재하지 않는 ID 수정
    result = repo.update("non-existent-id", {"name": "없음"})
    print(f"[존재하지 않는 ID 수정] → {result}")

    # 존재하지 않는 ID 삭제
    result = repo.delete("non-existent-id")
    print(f"[존재하지 않는 ID 삭제] → {result}")

    # 유효성 검사: 빈 데이터
    try:
        repo.create({})
    except ValidationError as e:
        print(f"[ValidationError - 빈 데이터] → {e}")

    # 유효성 검사: 시스템 필드 직접 지정 시도
    try:
        repo.create({"id": "hack", "name": "침입자"})
    except ValidationError as e:
        print(f"[ValidationError - id 직접 지정] → {e}")


def run_model_validation_scenario() -> None:
    section("도메인 모델 유효성 검사 시나리오")

    # 정상 케이스
    user = User(name="테스트", email="test@example.com", age=20)
    user.validate()
    print(f"[User.validate() 정상] → {user.to_dict()}")

    # 필수 필드 누락
    try:
        empty_user = User()
        empty_user.validate()
    except ValueError as e:
        print(f"[ValueError - 필수 필드 누락] → {e}")

    # from_dict 역직렬화
    restored = User.from_dict({"name": "복원", "email": "restore@example.com", "age": 99, "unknown_field": "무시됨"})
    print(f"[User.from_dict() - 알 수 없는 필드 무시] → {restored.to_dict()}")


def show_json_file(storage_dir: str, collection: str) -> None:
    path = Path(storage_dir) / f"{collection}.json"
    section(f"저장된 JSON 파일 확인 ({path})")
    if path.exists():
        print(path.read_text(encoding="utf-8"))
    else:
        print("파일 없음")


# ------------------------------------------------------------------
# 진입점
# ------------------------------------------------------------------

if __name__ == "__main__":
    STORAGE_DIR = "data"

    run_user_scenario(STORAGE_DIR)
    run_product_scenario(STORAGE_DIR)
    run_error_scenario(STORAGE_DIR)
    run_model_validation_scenario()
    show_json_file(STORAGE_DIR, "users")
    show_json_file(STORAGE_DIR, "products")

    print("\n\n[PoC 완료] 모든 시나리오 정상 실행")
