# Supabase 설정 수정 방법

관리자 패널에서 사용자 목록이 표시되지 않는 문제를 해결하기 위해 다음 단계를 따라주세요:

## 1. Supabase Dashboard 접속
- https://app.supabase.com/ 에 접속
- 프로젝트 선택

## 2. SQL Editor에서 정책 추가
SQL Editor → New Query에서 다음 SQL을 실행하세요:

```sql
-- 기존 정책 삭제 (중복 방지)
DROP POLICY IF EXISTS "Allow profile creation" ON user_profiles;
DROP POLICY IF EXISTS "Allow admin view" ON user_profiles;

-- 새 정책 생성
CREATE POLICY "Allow profile creation" ON user_profiles
    FOR INSERT WITH CHECK (true);

CREATE POLICY "Allow admin view" ON user_profiles
    FOR SELECT USING (true);
```

## 3. 트리거 확인
다음 SQL로 트리거가 제대로 설정되어 있는지 확인:

```sql
-- 트리거 재생성
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();
```

## 4. 애플리케이션 재시작
위 설정 후 애플리케이션을 다시 실행하고 회원가입을 테스트해보세요.

## 문제가 계속되면
- Authentication → Settings에서 "Enable email confirmations"가 OFF인지 확인
- SQL Editor에서 `SELECT * FROM user_profiles;`로 데이터 확인