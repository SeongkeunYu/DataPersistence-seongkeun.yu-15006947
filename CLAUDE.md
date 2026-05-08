# 데이터 영속성 처리 PoC

## 프로젝트 개요
Python을 사용한 데이터 영속성 처리 라이브러리 PoC
JSON 형태의 데이터 저장, 변경, 삭제, 조회 등 CRUD 기능에 대한 PoC 목표

## 기술 스택
- Language: Python 3.x
- 표준 라이브러리: `json`, `os`, `pathlib`, `uuid`, `datetime`, `threading`, `abc`, `dataclasses`
- 외부 라이브러리 (pydantic PoC): `pydantic` v2.13.4

## 디렉토리 구조
```
DataPersistence/
├── CLAUDE.md
├── PRD.md
├── main.py                       # 표준 라이브러리 PoC 진입점
├── main_pydantic.py              # pydantic PoC 진입점
├── storage/
│   ├── __init__.py
│   ├── base_repository.py        # BaseRepository (ABC), StorageError, ValidationError
│   ├── json_repository.py        # JSON 파일 기반 구현체 (표준 라이브러리)
│   └── pydantic_repository.py    # JSON 파일 기반 구현체 (pydantic)
├── models/
│   ├── __init__.py
│   ├── base_model.py             # BaseModel (dataclass 기반)
│   └── pydantic_model.py         # PydanticBaseModel (pydantic 기반)
└── data/                         # 런타임 생성 — JSON 저장 디렉토리
    ├── users.json
    ├── products.json
    ├── p_users.json              # pydantic PoC용
    └── p_products.json           # pydantic PoC용
```

## 핵심 설계

### BaseRepository (ABC) — `storage/base_repository.py`
- `create` / `find_by_id` / `find_all` / `find_by` / `update` / `delete` 6개 추상 메서드
- `StorageError`, `ValidationError` 커스텀 예외 정의

### JsonRepository — `storage/json_repository.py`
- `{storage_dir}/{collection}.json` 파일 단위로 컬렉션 분리
- 레코드 생성 시 UUID v4(`id`), ISO 8601 타임스탬프(`created_at`, `updated_at`) 자동 부여
- `os.replace()` 기반 원자적 쓰기로 쓰기 중 프로세스 종료 시 기존 파일 보존
- `threading.Lock`으로 단일 프로세스 내 스레드 안전성 확보
- `id`, `created_at`, `updated_at` 직접 지정 시 `ValidationError` 발생

### BaseModel — `models/base_model.py`
- `dataclass` 기반, `REQUIRED_FIELDS` 클래스 변수로 필수 필드 선언
- `to_dict()` / `from_dict()` / `validate()` 제공
- `from_dict()`에서 알 수 없는 필드는 자동 무시

### PydanticBaseModel — `models/pydantic_model.py`
- `pydantic.BaseModel` 상속, `id` / `created_at` / `updated_at` 공통 필드 내장
- `to_record()` (`model_dump(mode="json")`) / `from_record()` (`model_validate()`) 제공
- `extra="ignore"`로 알 수 없는 필드 자동 무시, `validate_assignment=True`로 수정 시 재검증

### PydanticRepository — `storage/pydantic_repository.py`
- Generic(`T: PydanticBaseModel`) 타입 파라미터로 모델 클래스 주입
- `create` / `update` 시 pydantic `ValidationError`를 `ValidationError`로 래핑 후 필드 단위 상세 메시지 출력
- `json_schema()` 메서드로 `model_json_schema()` 노출

## PoC 성공 기준 결과 (2026-05-08)

### 표준 라이브러리 (`main.py`)

| 기준 | 결과 |
|------|------|
| User 도메인 CRUD 6가지 시나리오 | 통과 |
| 원자적 쓰기로 파일 손상 방지 | 통과 |
| Product 도메인 5줄 추가 (확장성) | 통과 |
| data/*.json 육안 확인 가능 | 통과 |

### pydantic (`main_pydantic.py`, pydantic v2.13.4)

| 기준 | 결과 |
|------|------|
| 기본 CRUD 6가지 시나리오 | 통과 |
| 런타임 타입 강제 변환 (`"28"` str → `28` int) | 통과 |
| `@field_validator` 커스텀 검사 (이메일 형식, 이름 특수문자 등) | 통과 |
| `@model_validator` 교차 필드 검사 (price/stock 일관성) | 통과 |
| 다중 오류 동시 수집 및 필드 단위 메시지 출력 | 통과 |
| `model_json_schema()` 자동 JSON Schema 생성 | 통과 |

## 표준 라이브러리 vs pydantic 비교

| 항목 | 표준 라이브러리 | pydantic v2 |
|------|----------------|-------------|
| 타입 검사 | 수동 (`isinstance`) | 자동 (선언만으로 적용) |
| 타입 강제 변환 | 직접 구현 필요 | 자동 (`"28"` → `28`) |
| 커스텀 validator | 수동 메서드 작성 | `@field_validator` 데코레이터 |
| 교차 필드 검증 | 수동 구현 필요 | `@model_validator` 데코레이터 |
| 오류 메시지 | 직접 포맷 | 필드 단위 자동 수집·포맷 |
| JSON Schema 생성 | 불가 | `model_json_schema()` 자동 생성 |
| 외부 의존성 | 없음 | pydantic 설치 필요 |
| 직렬화 | `asdict()` | `model_dump(mode="json")` |

## 오류 처리 동작 확인

| 상황 | 동작 |
|------|------|
| 존재하지 않는 ID 조회 | `None` 반환 |
| 존재하지 않는 ID 수정·삭제 | `None` / `False` 반환 |
| 빈 data로 create 호출 | `ValidationError` 발생 |
| 시스템 필드(`id`) 직접 지정 | `ValidationError` 발생 |
| 손상된 JSON 파일 | `StorageError` 발생 |
