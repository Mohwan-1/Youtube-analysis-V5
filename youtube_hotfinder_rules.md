# 🛡️ YouTube Hot Finder - Development Rules

## 📋 개발 규칙 및 가이드라인

이 문서는 YouTube Hot Finder 프로젝트의 개발 표준과 규칙을 정의합니다. 모든 개발자는 이 규칙을 준수해야 합니다.

---

## 🎯 프로젝트 목표와 원칙

### 핵심 가치
1. **사용자 중심**: 유튜브 크리에이터의 실제 니즈 해결
2. **신뢰성**: 정확하고 일관된 데이터 제공
3. **성능**: 빠른 응답시간과 효율적인 리소스 사용
4. **확장성**: 사용자 증가에 대응 가능한 아키텍처
5. **보안**: 사용자 데이터와 API 키 보호

---

## 🏗️ 아키텍처 원칙

### 시스템 설계
- **MSA 지향**: 기능별로 모듈화된 구조
- **API First**: REST API를 중심으로 한 설계
- **Database Per Service**: 서비스별 독립적인 데이터베이스
- **Stateless**: 서버 상태를 최소화하여 확장성 확보

### 기술 스택 제한
```yaml
Frontend:
  - Framework: React 18+ (필수)
  - UI Library: Material-UI v5 (권장)
  - State: Redux Toolkit (복잡한 상태), React Query (서버 상태)
  - 금지: jQuery, Bootstrap (성능상 이유)

Backend:
  - Language: Python 3.9+ (필수)
  - Framework: FastAPI (필수)
  - ORM: SQLAlchemy 2.0+ (필수)
  - 금지: Django (프로젝트 복잡도 대비 과도함)

Database:
  - Primary: PostgreSQL 14+ (필수)
  - Cache: Redis 7+ (필수)
  - 금지: MySQL (JSON 처리 한계), SQLite (운영환경)
```

---

## 📁 파일 구조 규칙

### Frontend 구조
```
frontend/src/
├── components/           # 재사용 가능한 UI 컴포넌트
│   ├── common/          # 공통 컴포넌트 (Button, Input 등)
│   ├── layout/          # 레이아웃 컴포넌트 (Header, Sidebar)
│   └── domain/          # 도메인별 컴포넌트 (SearchForm, ResultTable)
├── pages/               # 페이지 컴포넌트 (1 route = 1 page)
├── hooks/               # 커스텀 React 훅
├── services/            # API 호출 로직
├── store/               # Redux store 설정
├── utils/               # 순수 함수 유틸리티
└── types/               # TypeScript 타입 정의
```

### Backend 구조
```
backend/app/
├── api/                 # API 라우터
│   ├── v1/             # API 버전별 라우터
│   └── deps.py         # 의존성 주입
├── core/                # 핵심 설정
│   ├── config.py       # 환경 설정
│   ├── security.py     # 보안 관련
│   └── database.py     # 데이터베이스 연결
├── models/              # SQLAlchemy 모델
├── schemas/             # Pydantic 스키마
├── services/            # 비즈니스 로직
├── utils/               # 헬퍼 함수
└── tests/               # 테스트 코드
```

---

## 💻 코딩 표준

### Python 코딩 스타일
```python
# 필수 사용 도구
- Black (코드 포매터)
- isort (import 정렬)  
- flake8 (린터)
- mypy (타입 체커)

# 네이밍 컨벤션
class UserService:           # 클래스: PascalCase
    def get_user_data(self): # 함수: snake_case
        user_id = 123        # 변수: snake_case
        API_KEY = "..."      # 상수: UPPER_CASE

# 금지사항
- 한글 변수명 사용 금지
- 1글자 변수명 금지 (i, j 제외)
- 매직 넘버 사용 금지
```

### JavaScript/TypeScript 스타일
```typescript
// 필수 사용 도구
- ESLint (린터)
- Prettier (포매터)
- TypeScript (타입 체커)

// 네이밍 컨벤션
interface UserData {}        // 인터페이스: PascalCase
const getUserData = () => {} // 함수: camelCase
const USER_API_URL = ""      // 상수: UPPER_CASE

// 컴포넌트 규칙
const SearchForm: React.FC = () => {
  // 1. State 선언
  const [keyword, setKeyword] = useState('');
  
  // 2. API 호출 훅
  const { data, loading } = useSearchData();
  
  // 3. 이벤트 핸들러
  const handleSearch = useCallback(() => {
    // 로직
  }, [dependency]);
  
  // 4. JSX 반환
  return <div>...</div>;
};
```

---

## 🔐 보안 규칙

### API 키 관리
```bash
# 환경변수 사용 (필수)
YOUTUBE_API_KEY=your_api_key_here

# 코드에 직접 삽입 금지
❌ const API_KEY = "AIzaSyBvOiI2..."  # 절대 금지
✅ const API_KEY = process.env.YOUTUBE_API_KEY
```

### 데이터 보안
- **개인정보**: 사용자 IP, 검색 히스토리 등 최소한만 저장
- **암호화**: 민감 데이터는 AES-256 암호화
- **접근 제어**: Role-based access control 구현
- **로그**: 민감 정보 로그 기록 금지

### API 보안
```python
# Rate Limiting (필수)
@limiter.limit("100/hour")
def search_endpoint():
    pass

# Input Validation (필수)
from pydantic import BaseModel, validator

class SearchRequest(BaseModel):
    keyword: str
    max_results: int = 50
    
    @validator('keyword')
    def validate_keyword(cls, v):
        if len(v) > 100:
            raise ValueError('키워드는 100자를 초과할 수 없습니다')
        return v
```

---

## 📊 성능 규칙

### Database 최적화
```sql
-- 인덱스 필수 생성
CREATE INDEX idx_videos_upload_date ON videos(upload_date);
CREATE INDEX idx_channels_subscriber_count ON channels(subscriber_count);

-- N+1 쿼리 방지
SELECT v.*, c.name FROM videos v 
JOIN channels c ON v.channel_id = c.id;  -- 조인 사용

-- 페이지네이션 필수
SELECT * FROM videos 
ORDER BY upload_date DESC 
LIMIT 20 OFFSET 40;
```

### API 성능
- **응답시간**: 95% 요청이 3초 이내 응답
- **캐싱**: Redis로 자주 조회되는 데이터 30분 캐싱
- **배치 처리**: YouTube API 호출 최적화
- **압축**: gzip 압축 필수 적용

### Frontend 성능  
```javascript
// 코드 스플리팅 (필수)
const SearchPage = lazy(() => import('./pages/SearchPage'));

// 메모화 적용
const ExpensiveComponent = memo(({ data }) => {
  const processedData = useMemo(() => 
    processLargeData(data), [data]);
  
  return <div>{processedData}</div>;
});

// 이미지 최적화
<img 
  src={thumbnail} 
  loading="lazy"           // 지연 로딩
  width={320} height={180} // 명시적 크기
  alt="Video thumbnail"    // 접근성
/>
```

---

## 🧪 테스트 규칙

### 테스트 커버리지
- **Backend**: 최소 80% 이상
- **Frontend**: 최소 70% 이상  
- **Critical Path**: 100% 커버리지 필수

### 테스트 구조
```python
# Backend 테스트 구조
def test_search_api_success():
    """성공 케이스 테스트"""
    # Given
    request_data = {"keyword": "music", "max_results": 10}
    
    # When  
    response = client.post("/api/search", json=request_data)
    
    # Then
    assert response.status_code == 200
    assert "task_id" in response.json()

def test_search_api_invalid_keyword():
    """실패 케이스 테스트"""
    # Given
    request_data = {"keyword": "", "max_results": 10}
    
    # When
    response = client.post("/api/search", json=request_data)
    
    # Then
    assert response.status_code == 422
```

### 테스트 데이터
- **Mock 데이터**: 외부 API 호출은 Mock 처리
- **Fixture**: 재사용 가능한 테스트 데이터 활용
- **Clean up**: 각 테스트 후 데이터 정리

---

## 🔄 Git 워크플로우

### 브랜치 전략
```
main                    # 운영 배포 브랜치
├── develop            # 개발 통합 브랜치  
├── feature/USER-123   # 기능 개발 브랜치
├── hotfix/BUG-456     # 긴급 수정 브랜치
└── release/v1.2.0     # 릴리즈 브랜치
```

### 커밋 메시지 규칙
```bash
# 형식
<type>(<scope>): <description>

# 예시
feat(search): YouTube API 검색 기능 추가
fix(ui): 테이블 정렬 버그 수정  
docs(readme): API 문서 업데이트
style(component): 코드 포매팅 적용
refactor(service): 검색 로직 리팩토링
test(api): 검색 API 테스트 코드 추가
chore(deps): 패키지 버전 업데이트
```

### Pull Request 규칙
- **제목**: 명확하고 구체적으로 작성
- **설명**: 변경사항과 이유 상세히 기록
- **리뷰어**: 최소 1명 이상 지정
- **테스트**: 모든 테스트 통과 후 머지
- **Squash**: 작은 커밋들은 squash 머지

---

## 📋 코드 리뷰 가이드라인

### 리뷰 포인트
1. **기능성**: 요구사항 충족 여부
2. **성능**: 병목 지점 및 최적화 가능성
3. **보안**: 보안 취약점 점검  
4. **가독성**: 코드 이해 용이성
5. **테스트**: 테스트 코드 품질

### 리뷰 프로세스
1. **자동 검사**: CI/CD 파이프라인 통과 확인
2. **수동 리뷰**: 코드 로직 및 설계 검토
3. **피드백**: 건설적이고 구체적인 코멘트
4. **승인**: 모든 이슈 해결 후 승인

---

## 🚀 배포 규칙

### 환경별 배포
- **Development**: develop 브랜치 자동 배포
- **Staging**: release 브랜치 수동 배포
- **Production**: main 브랜치 수동 배포 (승인 필요)

### 배포 체크리스트
- [ ] 모든 테스트 통과
- [ ] 코드 리뷰 완료
- [ ] 문서 업데이트
- [ ] 데이터베이스 마이그레이션 확인
- [ ] 환경변수 설정 확인
- [ ] 롤백 계획 수립

### 모니터링
- **로그 레벨**: 운영환경에서 DEBUG 로그 금지
- **에러 추적**: Sentry 연동 필수
- **성능 모니터링**: APM 도구 활용
- **알림**: 중요 에러 발생시 Slack 알림

---

## 📚 문서화 규칙

### API 문서
- **OpenAPI**: Swagger 자동 생성 문서 활용
- **예시**: 모든 엔드포인트에 요청/응답 예시 포함
- **에러 코드**: HTTP 상태 코드와 에러 메시지 명시

### 코드 문서
```python
def calculate_hourly_views(views: int, upload_date: datetime) -> float:
    """
    시간당 조회수를 계산합니다.
    
    Args:
        views: 총 조회수
        upload_date: 업로드 날짜
        
    Returns:
        시간당 조회수 (소수점 1자리)
        
    Raises:
        ValueError: 조회수가 음수인 경우
        
    Examples:
        >>> calculate_hourly_views(1000, datetime.now() - timedelta(hours=10))
        100.0
    """
    pass
```

### README 관리
- **설치 가이드**: 단계별 설치 방법 명시
- **사용법**: 스크린샷과 함께 구체적 설명
- **API 문서**: 주요 엔드포인트 사용법
- **FAQ**: 자주 묻는 질문과 해결책
- **변경 이력**: CHANGELOG.md 파일 별도 관리

---

## 🐛 에러 처리 규칙

### 에러 분류
```python
# HTTP 상태 코드별 처리
200: 성공
400: 잘못된 요청 (사용자 입력 오류)
401: 인증 실패 (API 키 오류)  
403: 권한 없음 (할당량 초과)
404: 리소스 없음 (채널/영상 삭제)
429: 요청 한도 초과 (Rate limit)
500: 서버 내부 오류
503: 서비스 일시 중단 (API 점검)
```

### 에러 메시지 규칙
```python
# 사용자 친화적 메시지
class ErrorMessages:
    INVALID_KEYWORD = "키워드는 1-100자 사이여야 합니다."
    API_QUOTA_EXCEEDED = "일일 검색 한도를 초과했습니다. 내일 다시 시도해주세요."
    NETWORK_ERROR = "인터넷 연결을 확인해주세요."
    SERVER_ERROR = "일시적인 오류입니다. 잠시 후 다시 시도해주세요."
    
# 개발자용 상세 로그
logger.error(
    "YouTube API quota exceeded",
    extra={
        "api_key": api_key_masked,
        "endpoint": "/search",
        "quota_remaining": 0,
        "reset_time": next_reset_time
    }
)
```

### 재시도 로직
```python
import tenacity

@tenacity.retry(
    retry=tenacity.retry_if_exception_type(httpx.RequestError),
    stop=tenacity.stop_after_attempt(3),
    wait=tenacity.wait_exponential(multiplier=1, min=4, max=10)
)
async def call_youtube_api(params: dict):
    """YouTube API 호출 with 재시도"""
    pass
```

---

## 📈 성능 모니터링

### 핵심 지표 (KPI)
```yaml
응답 시간:
  - 검색 API: < 5초 (95%)
  - 결과 조회: < 1초 (95%)
  - 페이지 로드: < 3초 (95%)

처리량:
  - 동시 사용자: 100명
  - 초당 요청: 50 RPS
  - 일일 검색: 10,000회

가용성:
  - 서비스 가동률: > 99.5%
  - 데이터베이스: > 99.9%
  - 외부 API: > 95% (YouTube API 의존)
```

### 알림 기준
```python
# Slack 알림 조건
ALERT_CONDITIONS = {
    "high_response_time": "평균 응답시간 > 10초 (5분간)",
    "high_error_rate": "에러율 > 5% (5분간)",
    "api_quota_warning": "YouTube API 할당량 < 20%",
    "database_connection": "DB 연결 실패 > 3회",
    "memory_usage": "메모리 사용률 > 85%",
    "disk_space": "디스크 사용률 > 90%"
}
```

---

## 🔒 데이터 보안 및 개인정보 보호

### 데이터 수집 원칙
- **최소 수집**: 서비스 제공에 필요한 최소한의 데이터만
- **명시적 동의**: 사용자에게 수집 목적 명확히 고지
- **보관 기간**: 불필요한 데이터는 자동 삭제 (30일 이후)
- **익명화**: 개인 식별 가능 정보 제거

### 저장소 보안
```python
# 민감 데이터 암호화
from cryptography.fernet import Fernet

class SecureStorage:
    def __init__(self):
        self.key = os.environ.get('ENCRYPTION_KEY')
        self.cipher = Fernet(self.key)
    
    def encrypt_api_key(self, api_key: str) -> str:
        return self.cipher.encrypt(api_key.encode()).decode()
    
    def decrypt_api_key(self, encrypted_key: str) -> str:
        return self.cipher.decrypt(encrypted_key.encode()).decode()
```

### 로그 보안
```python
# 민감 정보 마스킹
def mask_sensitive_data(data: dict) -> dict:
    masked = data.copy()
    
    # API 키 마스킹
    if 'api_key' in masked:
        masked['api_key'] = masked['api_key'][:8] + '***'
    
    # 이메일 마스킹  
    if 'email' in masked:
        email = masked['email']
        masked['email'] = email[:3] + '***@' + email.split('@')[1]
    
    return masked
```

---

## 🚦 배포 및 운영 규칙

### CI/CD 파이프라인
```yaml
# .github/workflows/deploy.yml
stages:
  1. Code Quality:
     - 린터 검사 (Black, ESLint)
     - 타입 체크 (mypy, TypeScript)
     - 보안 스캔 (bandit, npm audit)
  
  2. Testing:
     - 단위 테스트 (pytest, Jest)
     - 통합 테스트 (API 테스트)
     - E2E 테스트 (Playwright)
  
  3. Build:
     - Docker 이미지 빌드
     - 정적 파일 빌드
     - 의존성 검증
  
  4. Deploy:
     - Staging 배포 (자동)
     - 스모크 테스트
     - Production 배포 (수동)
```

### 운영 체크리스트
```bash
# 배포 전 체크
□ 코드 리뷰 완료
□ 모든 테스트 통과  
□ 데이터베이스 백업 완료
□ 환경변수 설정 검증
□ SSL 인증서 유효성 확인
□ 로드밸런서 상태 점검
□ 모니터링 설정 확인

# 배포 후 체크
□ 서비스 가동 상태 확인
□ API 응답 시간 점검
□ 데이터베이스 연결 확인  
□ 로그 에러 여부 점검
□ 메트릭 정상 수집 확인
□ 사용자 기능 테스트
□ 롤백 계획 준비
```

---

## 📱 사용자 경험 (UX) 규칙

### 인터페이스 원칙
- **직관성**: 사용법을 설명하지 않아도 이해 가능
- **일관성**: 동일한 기능은 동일한 방식으로 작동
- **피드백**: 사용자 액션에 즉각적인 반응 제공
- **오류 방지**: 사용자 실수를 미연에 방지

### 접근성 (Accessibility)
```jsx
// WCAG 2.1 AA 준수
<button
  aria-label="검색 시작"           // 스크린 리더 지원
  disabled={isLoading}            // 상태 표시
  className="focus:ring-2"        // 키보드 포커스
>
  {isLoading ? '검색 중...' : '검색'}
</button>

// 색상 대비 비율 4.5:1 이상
.primary-button {
  background: #1976d2;  /* 충분한 대비 */
  color: #ffffff;
}

// 키보드 네비게이션 지원
<div
  tabIndex={0}
  onKeyDown={(e) => e.key === 'Enter' && handleClick()}
  role="button"
>
```

### 로딩 상태 관리
```jsx
// 로딩 상태별 UI
const LoadingStates = {
  idle: <SearchForm />,
  loading: <SearchSpinner message="검색 중..." />,
  success: <ResultTable data={results} />,
  error: <ErrorMessage retry={handleRetry} />
};

// 스켈레톤 로딩 (권장)
const TableSkeleton = () => (
  <div className="animate-pulse">
    {[...Array(5)].map((_, i) => (
      <div key={i} className="h-12 bg-gray-200 mb-2 rounded" />
    ))}
  </div>
);
```

---

## 🎯 마지막 점검 사항

### 출시 전 최종 체크리스트

#### 기능 검증
- [ ] 모든 핵심 기능 정상 동작
- [ ] 에러 시나리오 대응 완료
- [ ] 크로스 브라우저 호환성 검증
- [ ] 모바일 반응형 확인
- [ ] 성능 기준 충족 확인

#### 보안 검증
- [ ] API 키 노출 방지 확인
- [ ] SQL 인젝션 방지 완료
- [ ] XSS 공격 방지 완료
- [ ] CSRF 토큰 적용
- [ ] HTTPS 강제 적용

#### 운영 준비
- [ ] 모니터링 대시보드 구성
- [ ] 로그 수집 시스템 연동
- [ ] 백업 시스템 구축
- [ ] 장애 대응 매뉴얼 작성
- [ ] 고객 지원 채널 준비

#### 문서화 완료
- [ ] 사용자 가이드 작성
- [ ] API 문서 최신화
- [ ] 운영 매뉴얼 작성
- [ ] FAQ 페이지 구성
- [ ] 개발자 문서 완료

---

## 📞 긴급 연락망

### 장애 대응 체계
```
Level 1 (경미한 장애):
  → 개발팀 Slack 알림
  → 4시간 내 해결

Level 2 (보통 장애):  
  → 개발팀 + PM 전화 알림
  → 2시간 내 해결

Level 3 (심각한 장애):
  → 전체 팀 긴급 소집
  → 1시간 내 해결 또는 서비스 중단
```

### 담당자 연락처
- **프로젝트 매니저**: [PM 연락처]
- **백엔드 리드**: [Backend Lead 연락처]  
- **프론트엔드 리드**: [Frontend Lead 연락처]
- **데브옵스**: [DevOps 연락처]
- **QA**: [QA 연락처]

---

**🎯 이 문서는 YouTube Hot Finder 프로젝트의 품질과 안정성을 보장하기 위한 가이드라인입니다. 모든 개발자는 이 규칙을 숙지하고 준수해야 합니다.**

**📝 문서 수정이 필요한 경우, 팀 전체의 합의를 통해 업데이트합니다.**