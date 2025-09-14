# 🔥 YouTube Hot Finder

유튜브 트렌딩 키워드 분석 및 채널 성과 측정 도구

![YouTube Hot Finder](https://via.placeholder.com/800x400/667eea/white?text=YouTube+Hot+Finder)

## 📖 프로젝트 개요

YouTube Hot Finder는 유튜브 크리에이터들이 **핫한 키워드를 발견**하고, **경쟁도가 낮으면서 조회수 잠재력이 높은** 틈새 주제를 찾을 수 있도록 도와주는 분석 도구입니다.

### 🎯 주요 기능
- ✅ 키워드 기반 유튜브 영상 분석
- ✅ 시간당 조회수 계산 및 트렌드 분석  
- ✅ 채널별 성과 지표 측정
- ✅ 실시간 데이터 수집 및 분석
- ✅ 다양한 필터링 및 정렬 옵션
- ✅ Excel/CSV 데이터 내보내기

## 🖥️ 화면 구성

### 메인 인터페이스
```
┌─────────────────┬─────────────────┐
│   좌측 설정      │   우측 키워드    │
│   - 채널랭크명   │   - 키워드 입력  │  
│   - 조회 범위    │   - 국가 설정    │
│   - 경과 일수    │   - 언어 설정    │
│   - 시간당조회수 │   - 최소조회수   │
│   - API 대기시간 │   - 옵션 체크    │
└─────────────────┴─────────────────┘
```

### 결과 테이블
| 채널명 | 제목 | 업로드 | 조회수 | 시간당 | 구독자수 | 좋아요/구독자수 | 예상점검 | 예상링크 |
|--------|------|--------|--------|--------|----------|----------------|----------|----------|
| 📹     | ...  | ...    | ...    | ...    | ...      | ...            | ...      | ...      |

## 🛠️ 기술 스택

### Frontend
- **Framework**: React.js 18+
- **UI Library**: Material-UI v5
- **State Management**: Redux Toolkit
- **Charts**: Chart.js / Recharts
- **Styling**: Styled-components

### Backend  
- **Language**: Python 3.9+
- **Framework**: FastAPI
- **Database**: PostgreSQL 14+
- **Cache**: Redis 7+
- **API**: YouTube Data API v3

### DevOps
- **Container**: Docker & Docker Compose
- **CI/CD**: GitHub Actions
- **Deployment**: AWS EC2 / Vercel
- **Monitoring**: Sentry

## 📋 시작하기

### 필수 조건
- Node.js 16+ 
- Python 3.9+
- PostgreSQL 14+
- Redis 7+
- YouTube Data API Key

### 1. 프로젝트 클론
```bash
git clone https://github.com/your-username/youtube-hot-finder.git
cd youtube-hot-finder
```

### 2. 환경 변수 설정
```bash
# .env 파일 생성
cp .env.example .env

# 필요한 값들 설정
YOUTUBE_API_KEY=your_youtube_api_key
DATABASE_URL=postgresql://user:password@localhost:5432/youtube_db
REDIS_URL=redis://localhost:6379
```

### 3. Backend 설정
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### 4. Frontend 설정  
```bash
cd frontend
npm install
npm start
```

### 5. Docker로 실행 (선택사항)
```bash
docker-compose up -d
```

## 🔧 개발 가이드

### 프로젝트 구조
```
youtube-hot-finder/
├── frontend/                 # React 프론트엔드
│   ├── src/
│   │   ├── components/      # UI 컴포넌트
│   │   ├── pages/          # 페이지 컴포넌트  
│   │   ├── hooks/          # 커스텀 훅
│   │   ├── services/       # API 서비스
│   │   └── utils/          # 유틸리티
│   └── public/
├── backend/                 # Python 백엔드
│   ├── app/
│   │   ├── api/           # API 엔드포인트
│   │   ├── core/          # 핵심 로직
│   │   ├── models/        # 데이터베이스 모델
│   │   └── services/      # 비즈니스 로직
│   └── requirements.txt
├── docker-compose.yml       # Docker 설정
└── README.md
```

### API 엔드포인트
```
POST /api/search              # 키워드 검색 시작
GET  /api/results/{task_id}   # 검색 결과 조회  
GET  /api/channels/{id}       # 채널 상세 정보
POST /api/export              # 데이터 내보내기
GET  /api/settings            # 사용자 설정 조회
POST /api/settings            # 사용자 설정 저장
```

## 📊 사용 방법

### 1. 기본 검색
1. **키워드 입력**: 분석하고 싶은 키워드 입력
2. **설정 조정**: 좌측/우측 패널에서 필요한 옵션 설정
3. **검색 시작**: '검색' 버튼 클릭
4. **결과 확인**: 테이블에서 분석 결과 확인

### 2. 고급 필터링
- **채널 랭크**: 특정 카테고리로 한정 검색
- **시간 범위**: 최근 N일간 업로드된 영상만 분석  
- **조회수 필터**: 최소/최대 조회수 범위 설정
- **국가/언어**: 특정 지역/언어로 제한

### 3. 결과 분석
- **정렬**: 각 컬럼 클릭으로 정렬
- **하이라이트**: 높은 성과 지표는 색상으로 강조
- **내보내기**: Excel/CSV 형태로 데이터 다운로드

## 🔑 YouTube API 설정

### 1. Google Cloud Console에서 API 키 발급
1. [Google Cloud Console](https://console.cloud.google.com/) 접속
2. 새 프로젝트 생성 또는 기존 프로젝트 선택
3. YouTube Data API v3 활성화
4. 사용자 인증 정보에서 API 키 생성

### 2. API 쿼터 관리
- **일일 할당량**: 10,000 units (기본)
- **요청당 비용**: 검색 1회 = 100 units
- **권장사항**: 여러 API 키 로테이션 사용

## 📈 성능 최적화

### 캐싱 전략
- **Redis**: API 응답 결과 30분 캐싱
- **Database**: 채널 정보 24시간 캐싱
- **Frontend**: React Query로 클라이언트 캐싱

### API 최적화
- **배치 처리**: 여러 요청을 묶어서 처리
- **Rate Limiting**: API 호출 속도 제한
- **Error Handling**: 재시도 로직 및 fallback

## 🧪 테스트

### Backend 테스트
```bash
cd backend
pytest tests/
pytest --cov=app tests/  # 커버리지 포함
```

### Frontend 테스트
```bash
cd frontend  
npm test
npm run test:coverage
```

### E2E 테스트
```bash
npm run test:e2e
```

## 📦 배포

### Production 빌드
```bash
# Frontend 빌드
cd frontend && npm run build

# Backend 빌드  
cd backend && docker build -t youtube-hotfinder .
```

### AWS 배포
```bash
# Docker 이미지 ECR 푸시
aws ecr get-login-password | docker login --username AWS --password-stdin
docker push your-account.dkr.ecr.region.amazonaws.com/youtube-hotfinder

# ECS 서비스 업데이트
aws ecs update-service --cluster your-cluster --service youtube-hotfinder
```

## 🤝 기여하기

### 개발 워크플로우
1. 이슈 생성 또는 기존 이슈 선택
2. 브랜치 생성: `git checkout -b feature/issue-number`
3. 개발 및 테스트
4. 커밋: `git commit -m "feat: 새로운 기능 추가"`
5. PR 생성 및 리뷰 요청

### 커밋 컨벤션
- `feat`: 새로운 기능
- `fix`: 버그 수정  
- `docs`: 문서 수정
- `style`: 코드 스타일 변경
- `refactor`: 코드 리팩토링
- `test`: 테스트 코드
- `chore`: 기타 변경사항

## 📄 라이선스

이 프로젝트는 MIT 라이선스 하에 배포됩니다. 자세한 내용은 [LICENSE](LICENSE) 파일을 참조하세요.

## 📞 문의 및 지원

- **이슈 리포트**: [GitHub Issues](https://github.com/your-username/youtube-hot-finder/issues)
- **기능 요청**: [GitHub Discussions](https://github.com/your-username/youtube-hot-finder/discussions)
- **이메일**: contact@youtube-hotfinder.com

---

⭐ **이 프로젝트가 도움이 되셨다면 스타를 눌러주세요!**