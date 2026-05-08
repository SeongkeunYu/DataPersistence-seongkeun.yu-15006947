"""
orjson 기반 데이터 영속성 처리 PoC
표준 json 방식(main.py)과 비교하여 orjson이 제공하는 기능을 검증한다.
  - bytes 반환 방식 및 파일 I/O
  - datetime / UUID 네이티브 직렬화
  - 직렬화 옵션 (OPT_INDENT_2, OPT_SORT_KEYS, OPT_SERIALIZE_NUMPY 등)
  - 표준 json 대비 직렬화 속도 비교
"""
import json
import time
import uuid
from datetime import datetime, timezone

import orjson

from storage.orjson_repository import OrjsonRepository
from storage.base_repository import ValidationError, StorageError


# ------------------------------------------------------------------
# 출력 헬퍼
# ------------------------------------------------------------------

def section(title: str) -> None:
    print(f"\n{'=' * 55}")
    print(f"  {title}")
    print('=' * 55)


def show(label: str, data) -> None:
    print(f"[{label}]")
    if data is None:
        print("  None")
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


# ------------------------------------------------------------------
# PoC 시나리오
# ------------------------------------------------------------------

def run_basic_crud(storage_dir: str) -> None:
    section("기본 CRUD 시나리오")
    repo = OrjsonRepository(collection="o_users", storage_dir=storage_dir)

    u1 = repo.create({"name": "홍길동", "email": "hong@example.com", "age": 30})
    u2 = repo.create({"name": "김철수", "email": "kim@example.com", "age": 25})
    u3 = repo.create({"name": "홍길동", "email": "hong2@example.com", "age": 35})
    show("Create: 홍길동", u1)

    show("find_by_id", repo.find_by_id(u1["id"]))
    show("find_all", repo.find_all())
    show("find_by(name=홍길동)", repo.find_by(name="홍길동"))

    updated = repo.update(u1["id"], {"email": "new@example.com", "age": 31})
    show("update", updated)

    print(f"\n[delete 김철수] -> {repo.delete(u2['id'])}")
    show("삭제 후 전체", repo.find_all())


def run_native_types(storage_dir: str) -> None:
    section("datetime / UUID 네이티브 직렬화 검증")

    now = datetime.now(timezone.utc)
    uid = uuid.uuid4()

    # 표준 json: datetime, UUID는 직접 직렬화 불가
    print("  [표준 json] datetime 직렬화 시도:")
    try:
        json.dumps({"ts": now})
    except TypeError as e:
        print(f"    TypeError: {e}")

    print("  [표준 json] UUID 직렬화 시도:")
    try:
        json.dumps({"id": uid})
    except TypeError as e:
        print(f"    TypeError: {e}")

    # orjson: 네이티브 지원
    print("\n  [orjson] datetime 직렬화:")
    result = orjson.dumps({"ts": now})
    print(f"    {result.decode()}")

    print("  [orjson] UUID 직렬화:")
    result = orjson.dumps({"id": uid})
    print(f"    {result.decode()}")

    # 레포지토리에서도 UUID/datetime 객체를 str 변환 없이 사용함을 확인
    repo = OrjsonRepository(collection="o_users", storage_dir=storage_dir)
    record = repo.create({"name": "타입테스트", "email": "t@t.com", "age": 1})
    print(f"\n  [Repository] id 타입:         {type(record['id']).__name__} (값: {record['id']})")
    print(f"  [Repository] created_at 타입: {type(record['created_at']).__name__} (값: {record['created_at']})")


def run_options(storage_dir: str) -> None:
    section("orjson 직렬화 옵션 비교")

    sample = [{"name": "홍길동", "age": 30, "email": "hong@example.com"}]

    print("  [OPT_INDENT_2] 들여쓰기 2칸:")
    print(orjson.dumps(sample, option=orjson.OPT_INDENT_2).decode())

    print("  [OPT_INDENT_2 | OPT_SORT_KEYS] 키 정렬:")
    print(orjson.dumps(sample, option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS).decode())

    print("  [기본 (compact)] 공백 없음:")
    print(orjson.dumps(sample).decode())


def run_performance_benchmark(storage_dir: str) -> None:
    section("직렬화 성능 비교 (표준 json vs orjson)")

    RECORD_COUNT = 5_000
    REPEAT = 10

    records = [
        {
            "id": str(uuid.uuid4()),
            "name": f"사용자{i}",
            "email": f"user{i}@example.com",
            "age": i % 100,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        for i in range(RECORD_COUNT)
    ]

    # 직렬화 (dumps)
    t0 = time.perf_counter()
    for _ in range(REPEAT):
        json.dumps(records, ensure_ascii=False)
    std_dumps = (time.perf_counter() - t0) / REPEAT * 1000

    t0 = time.perf_counter()
    for _ in range(REPEAT):
        orjson.dumps(records)
    orj_dumps = (time.perf_counter() - t0) / REPEAT * 1000

    # 역직렬화 (loads)
    std_str = json.dumps(records, ensure_ascii=False)
    orj_bytes = orjson.dumps(records)

    t0 = time.perf_counter()
    for _ in range(REPEAT):
        json.loads(std_str)
    std_loads = (time.perf_counter() - t0) / REPEAT * 1000

    t0 = time.perf_counter()
    for _ in range(REPEAT):
        orjson.loads(orj_bytes)
    orj_loads = (time.perf_counter() - t0) / REPEAT * 1000

    print(f"  레코드 수: {RECORD_COUNT:,}건 / 반복: {REPEAT}회 평균\n")
    print(f"  {'항목':<12} {'표준 json':>12} {'orjson':>12} {'배속':>8}")
    print(f"  {'-'*46}")
    print(f"  {'직렬화(dumps)':<12} {std_dumps:>10.2f}ms {orj_dumps:>10.2f}ms {std_dumps/orj_dumps:>6.1f}x")
    print(f"  {'역직렬화(loads)':<12} {std_loads:>10.2f}ms {orj_loads:>10.2f}ms {std_loads/orj_loads:>6.1f}x")


def run_error_cases(storage_dir: str) -> None:
    section("오류 처리 시나리오")
    repo = OrjsonRepository(collection="o_users", storage_dir=storage_dir)

    print(f"[존재하지 않는 ID 조회] -> {repo.find_by_id('ghost-id')}")
    print(f"[존재하지 않는 ID 수정] -> {repo.update('ghost-id', {'age': 99})}")
    print(f"[존재하지 않는 ID 삭제] -> {repo.delete('ghost-id')}")

    try:
        repo.create({})
    except ValidationError as e:
        print(f"[빈 data] -> {e}")

    try:
        repo.create({"id": "hack", "name": "침입자"})
    except ValidationError as e:
        print(f"[시스템 필드 직접 지정] -> {e}")


def show_json_file(storage_dir: str, collection: str) -> None:
    from pathlib import Path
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

    run_basic_crud(STORAGE_DIR)
    run_native_types(STORAGE_DIR)
    run_options(STORAGE_DIR)
    run_performance_benchmark(STORAGE_DIR)
    run_error_cases(STORAGE_DIR)
    show_json_file(STORAGE_DIR, "o_users")

    print("\n\n[orjson PoC 완료] 모든 시나리오 정상 실행")
