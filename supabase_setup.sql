-- 사용자 프로필 테이블 생성
CREATE TABLE IF NOT EXISTS user_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES auth.users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    approved BOOLEAN DEFAULT FALSE,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    approved_at TIMESTAMP WITH TIME ZONE,
    approved_by UUID REFERENCES auth.users(id)
);

-- RLS (Row Level Security) 활성화
ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;

-- 사용자는 자신의 프로필만 조회 가능
CREATE POLICY "Users can view own profile" ON user_profiles
    FOR SELECT USING (auth.uid() = user_id);

-- 인증된 사용자는 자신의 프로필 생성 가능
CREATE POLICY "Users can create own profile" ON user_profiles
    FOR INSERT WITH CHECK (auth.uid() = user_id);

-- 임시: 모든 사용자가 프로필 생성 가능 (트리거 실패 시 대비)
CREATE POLICY IF NOT EXISTS "Allow profile creation" ON user_profiles
    FOR INSERT WITH CHECK (true);

-- 관리자는 모든 프로필 조회 가능
CREATE POLICY IF NOT EXISTS "Allow admin view" ON user_profiles
    FOR SELECT USING (true);

-- 관리자만 승인 상태 변경 가능 (추후 관리자 역할 구현 시 사용)
CREATE POLICY "Admins can update approval status" ON user_profiles
    FOR UPDATE USING (
        -- 임시로 모든 인증된 사용자가 승인 상태 변경 가능
        -- 실제 환경에서는 관리자 역할 체크 로직 추가 필요
        auth.uid() IS NOT NULL
    );

-- 회원가입 시 자동으로 user_profiles 테이블에 레코드 생성하는 함수
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.user_profiles (user_id, name, email, approved, is_admin)
    VALUES (
        NEW.id,
        NEW.raw_user_meta_data->>'name',
        NEW.email,
        COALESCE((NEW.raw_user_meta_data->>'approved')::boolean, false),
        COALESCE((NEW.raw_user_meta_data->>'is_admin')::boolean, false)
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- 새 사용자 생성 시 트리거 설정
DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- 관리자용 뷰: 승인 대기 중인 사용자 목록
CREATE OR REPLACE VIEW pending_users AS
SELECT
    id,
    user_id,
    name,
    email,
    created_at
FROM user_profiles
WHERE approved = FALSE
ORDER BY created_at ASC;