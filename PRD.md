# PRD: 데이터 영속성 처리 라이브러리 PoC

## 1. 프로젝트 개요

### 배경
Python 표준 라이브러리만으로 JSON 형태의 데이터를 파일 시스템에 저장·조회·수정·삭제할 수 있는 경량 영속성 처리 라이브러리의 실현 가능성을 검증한다.

### 목표
- 외부 의존성 없이 JSON 기반 CRUD 기능을 추상화한 인터페이스 설계
- 재사용 가능한 기반 클래스(Base Class)를 통해 다양한 도메인 모델에 확장 가능한 구조 확인
- 파일 I/O 신뢰성(원자적 쓰기, 동시성 기본 보호) 검증

### 범위 (Scope)
| 구분 | 포함 | 제외 |
|------|------|------|
| 저장소 | 로컬 파일시스템 JSON | DB, 클라우드 스토리지 |
| 직렬화 | JSON | CSV, XML, Pickle |
| 동시성 | 파일 락(단일 프로세스) | 멀티프로세스·분산 환경 |
| 스키마 | 런타임 유효성 검사 | 마이그레이션, 스키마 버전 관리 |

---

## 2. 기술 스택

- **Language**: Python 3.x
- **외부 의존성**: 없음 (표준 라이브러리만 사용)
  - `json`, `os`, `pathlib`, `uuid`, `datetime`, `threading`, `abc`

---

## 3. 기능 요구사항

### 3.1 핵심 CRUD

| ID | 기능 | 설명 |
|----|------|------|
| F-01 | Create | 새 레코드를 JSON 파일에 저장하고 자동 생성된 `id`를 반환한다 |
| F-02 | Read (단건) | `id`로 특정 레코드를 조회한다 |
| F-03 | Read (목록) | 저장된 전체 레코드를 리스트로 반환한다 |
| F-04 | Read (필터) | 지정한 필드·값 조건으로 레코드를 필터링한다 |
| F-05 | Update | `id`로 대상 레코드를 찾아 지정 필드를 갱신한다 |
| F-06 | Delete | `id`로 대상 레코드를 삭제한다 |

### 3.2 데이터 관리

| ID | 기능 | 설명 |
|----|------|------|
| F-07 | 자동 ID 부여 | 레코드 생성 시 UUID v4를 `id` 필드로 자동 할당한다 |
| F-08 | 타임스탬프 관리 | `created_at`, `updated_at` 필드를 ISO 8601 형식으로 자동 기록한다 |
| F-09 | 유효성 검사 | 저장 전 필수 필드 존재 여부 및 타입을 검사한다 |
| F-10 | 원자적 쓰기 | 임시 파일에 먼저 쓴 뒤 원본 파일로 교체하여 데이터 손상을 방지한다 |

### 3.3 저장소 설정

| ID | 기능 | 설명 |
|----|------|------|
| F-11 | 저장 경로 지정 | 초기화 시 JSON 파일 저장 디렉토리를 설정할 수 있다 |
| F-12 | 파일명 규칙 | `{collection_name}.json` 형식으로 컬렉션별 파일을 분리한다 |
| F-13 | 자동 디렉토리 생성 | 지정 경로가 없으면 자동으로 생성한다 |

---

## 4. 비기능 요구사항

| ID | 항목 | 기준 |
|----|------|------|
| NF-01 | 응답 속도 | 레코드 1,000건 이하에서 단건 조회 50 ms 이내 |
| NF-02 | 신뢰성 | 쓰기 중 프로세스 종료 시 기존 파일 보존 (원자적 쓰기) |
| NF-03 | 확장성 | `BaseRepository`를 상속해 새 도메인 모델을 10줄 이내로 추가 가능 |
| NF-04 | 가독성 | JSON 파일은 들여쓰기 2 spaces로 저장하여 사람이 직접 확인 가능 |
| NF-05 | 테스트 용이성 | 저장 경로를 주입받아 임시 디렉토리로 단위 테스트 가능 |

---

## 5. 디렉토리 구조

```
DataPersistence/
├── CLAUDE.md
├── PRD.md
├── main.py                        # 진입점 및 사용 예시 (User 도메인)
├── storage/
│   ├── __init__.py
│   ├── base_repository.py         # 추상 기반 클래스 (ABC)
│   └── json_repository.py         # JSON 파일 기반 구현체
├── models/
│   ├── __init__.py
│   └── base_model.py              # 도메인 모델 기반 클래스 (dataclass 활용)
└── data/                          # 런타임 생성 — JSON 저장 디렉토리
    └── (예: users.json)
```

---

## 6. 인터페이스 설계

### 6.1 `BaseRepository` (ABC)

```python
class BaseRepository(ABC):
    @abstractmethod
    def create(self, data: dict) -> dict: ...

    @abstractmethod
    def find_by_id(self, record_id: str) -> dict | None: ...

    @abstractmethod
    def find_all(self) -> list[dict]: ...

    @abstractmethod
    def find_by(self, **kwargs) -> list[dict]: ...

    @abstractmethod
    def update(self, record_id: str, data: dict) -> dict | None: ...

    @abstractmethod
    def delete(self, record_id: str) -> bool: ...
```

### 6.2 `JsonRepository` (구현체)

```python
class JsonRepository(BaseRepository):
    def __init__(self, collection: str, storage_dir: str = "data"):
        # collection 이름 기반으로 {storage_dir}/{collection}.json 관리
        ...
```

### 6.3 사용 예시

```python
repo = JsonRepository(collection="users")

# Create
user = repo.create({"name": "홍길동", "email": "hong@example.com"})
# → {"id": "uuid-...", "name": "홍길동", "email": "...", "created_at": "...", "updated_at": "..."}

# Read
repo.find_by_id(user["id"])
repo.find_all()
repo.find_by(name="홍길동")

# Update
repo.update(user["id"], {"email": "new@example.com"})

# Delete
repo.delete(user["id"])
```

---

## 7. 오류 처리

| 상황 | 처리 방식 |
|------|----------|
| 파일 없음 (최초 실행) | 빈 컬렉션으로 초기화 후 정상 처리 |
| 손상된 JSON 파일 | `JsonDecodeError` 래핑 후 `StorageError` 발생 |
| 존재하지 않는 ID 조회 | `find_by_id` → `None` 반환 |
| 존재하지 않는 ID 수정·삭제 | `update` → `None`, `delete` → `False` 반환 |
| 유효성 검사 실패 | `ValidationError` 발생 |

---

## 8. 성공 기준 (PoC Exit Criteria)

- [ ] `JsonRepository`로 User 도메인의 CRUD 6가지 시나리오 모두 동작 확인
- [ ] 쓰기 중 강제 종료 시 기존 JSON 파일 손상 없음 확인
- [ ] `BaseRepository`를 상속한 두 번째 도메인 모델(예: Product) 10분 내 추가 가능 확인
- [ ] `data/` 디렉토리의 JSON 파일을 텍스트 에디터로 열어 내용 육안 확인 가능

---

## 9. 향후 확장 고려사항 (PoC 이후)

- 인덱싱을 통한 대용량 데이터 조회 성능 개선
- 멀티프로세스 환경을 위한 파일 락 강화
- 암호화 저장 옵션
- SQLite 등 다른 백엔드로 교체 가능한 어댑터 패턴 적용
