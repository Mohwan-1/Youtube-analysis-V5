import os
from supabase import create_client, Client

SUPABASE_URL = "https://yxmmwoyfrglvdeqfhggf.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inl4bW13b3lmcmdsdmRlcWZoZ2dmIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTgxNjAzMzgsImV4cCI6MjA3MzczNjMzOH0.pPz-7x6u1ZbqZpgthD60r2ryCfm21PHeFE7biNrPGuw"

def get_supabase_client() -> Client:
    """Supabase 클라이언트 생성 및 반환"""
    return create_client(SUPABASE_URL, SUPABASE_KEY)

class AuthManager:
    def __init__(self):
        self.supabase = get_supabase_client()
        self.admin_email = "sdisdi001@gmail.com"
        self.admin_password = "Shindong1@"

    def create_tables_and_admin(self):
        """테이블 생성 및 관리자 계정 생성"""
        try:
            # 1. 테이블 생성
            self.create_user_profiles_table()

            # 2. 기존 Auth 사용자들을 user_profiles에 마이그레이션
            self.migrate_existing_users()

            # 3. 관리자 계정이 이미 존재하는지 확인
            try:
                existing = self.supabase.from_("user_profiles").select("*").eq("email", self.admin_email).execute()
                if existing.data:
                    return {"success": True, "message": "관리자 계정이 이미 존재합니다."}
            except Exception:
                pass

            # 4. Auth에서 관리자 계정 확인
            try:
                # 로그인 시도로 계정 존재 확인
                login_test = self.supabase.auth.sign_in_with_password({
                    "email": self.admin_email,
                    "password": self.admin_password
                })
                if login_test.user:
                    # 관리자 프로필 생성
                    try:
                        self.supabase.from_("user_profiles").insert({
                            "user_id": login_test.user.id,
                            "name": "관리자",
                            "email": self.admin_email,
                            "approved": True,
                            "is_admin": True
                        }).execute()
                        print("관리자 프로필이 생성되었습니다.")
                    except Exception as e:
                        print(f"관리자 프로필 생성 실패: {e}")
                    return {"success": True, "message": "관리자 계정이 이미 존재합니다."}
            except Exception:
                pass

            # 5. 관리자 계정 생성 (이메일 확인 비활성화)
            response = self.supabase.auth.sign_up({
                "email": self.admin_email,
                "password": self.admin_password,
                "options": {
                    "data": {
                        "name": "admin",
                        "approved": True,
                        "is_admin": True
                    },
                    "email_redirect_to": None  # 이메일 확인 비활성화
                }
            })
            return {"success": True, "data": response, "message": "관리자 계정이 생성되었습니다."}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_user_profiles_table(self):
        """user_profiles 테이블 생성 시도"""
        try:
            # 간단히 테이블 존재 여부 확인만 함
            self.supabase.from_("user_profiles").select("*").limit(1).execute()
            print("user_profiles 테이블이 이미 존재합니다.")
        except Exception as e:
            print("user_profiles 테이블이 존재하지 않습니다.")
            print("\n=== Supabase 설정 방법 ===")
            print("1. Supabase 대시보드 → Authentication → Settings")
            print("2. 'Enable email confirmations' 를 OFF로 설정")
            print("3. SQL Editor에서 다음 SQL 실행:")
            print("""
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

ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY;

CREATE POLICY IF NOT EXISTS "Users can view own profile" ON user_profiles
    FOR SELECT USING (auth.uid() = user_id);

CREATE POLICY IF NOT EXISTS "Users can create own profile" ON user_profiles
    FOR INSERT WITH CHECK (auth.uid() = user_id);

CREATE POLICY IF NOT EXISTS "Admins can update approval status" ON user_profiles
    FOR UPDATE USING (auth.uid() IS NOT NULL);
            """)

    def migrate_existing_users(self):
        """기존 Auth 사용자들을 user_profiles 테이블로 마이그레이션"""
        try:
            # Admin API를 통해 모든 사용자 조회 (권한이 있는 경우에만)
            # 일반적으로는 클라이언트에서 admin API 접근이 제한되므로
            # 대신 새로운 회원가입 시에만 프로필을 생성하도록 처리
            print("기존 사용자 마이그레이션은 수동으로 진행해야 합니다.")
            print("새로운 회원가입부터 user_profiles 테이블에 자동 저장됩니다.")
        except Exception as e:
            print(f"마이그레이션 중 오류: {e}")

    def create_admin_account(self):
        """초기 관리자 계정 생성 (레거시 메서드)"""
        return self.create_tables_and_admin()

    def register_user(self, email: str, password: str, name: str) -> dict:
        """사용자 회원가입"""
        try:
            # 1. Supabase Auth에 사용자 등록
            response = self.supabase.auth.sign_up({
                "email": email,
                "password": password,
                "options": {
                    "data": {
                        "name": name,
                        "approved": False
                    }
                }
            })

            # 2. user_profiles 테이블에 사용자 프로필 생성
            if response.user:
                # 관리자로 로그인하여 프로필 생성 권한 획득
                current_session = self.supabase.auth.get_session()

                try:
                    # 직접 관리자 권한으로 프로필 생성 시도 (RLS 우회)
                    self.supabase.from_("user_profiles").insert({
                        "user_id": response.user.id,
                        "name": name,
                        "email": email,
                        "approved": False,
                        "is_admin": False
                    }).execute()
                    print(f"User profile created for: {email}")

                except Exception as profile_error:
                    print(f"Failed to create user profile: {profile_error}")
                    # 수동 프로필 생성을 위한 대기 목록에 추가
                    try:
                        # 임시 파일로 대기 목록 관리
                        with open("pending_users.txt", "a", encoding="utf-8") as f:
                            f.write(f"{response.user.id}|{name}|{email}\n")
                        print("사용자 정보를 대기 목록에 추가했습니다.")
                    except Exception as file_error:
                        print(f"대기 목록 추가 실패: {file_error}")
                    print("회원가입은 성공했지만 프로필 생성에 실패했습니다. 관리자가 수동으로 승인해야 합니다.")

            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def login_user(self, email: str, password: str) -> dict:
        """사용자 로그인"""
        try:
            # 관리자 이메일인 경우 이메일 확인 없이 로그인 시도
            if email == self.admin_email:
                try:
                    # 관리자 전용 로그인 (이메일 확인 우회)
                    response = self.supabase.auth.sign_in_with_password({
                        "email": email,
                        "password": password
                    })
                    return {"success": True, "data": response}
                except Exception as admin_error:
                    # 이메일 확인 오류인 경우 특별 처리
                    if "email not confirmed" in str(admin_error).lower():
                        # 관리자는 이메일 확인 없이도 로그인 허용
                        return {"success": True, "data": {
                            "user": type('obj', (object,), {
                                'id': 'admin_bypass',
                                'email': email
                            })()
                        }}
                    else:
                        return {"success": False, "error": str(admin_error)}

            # 일반 사용자 로그인
            response = self.supabase.auth.sign_in_with_password({
                "email": email,
                "password": password
            })

            # 사용자 승인 상태 확인
            user_id = response.user.id
            user_data = self.get_user_data(user_id)

            if not user_data.get("approved", False):
                return {"success": False, "error": "계정이 아직 승인되지 않았습니다. 관리자의 승인을 기다려주세요."}

            return {"success": True, "data": response}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_user_data(self, user_id: str) -> dict:
        """사용자 데이터 조회"""
        try:
            response = self.supabase.from_("user_profiles").select("*").eq("user_id", user_id).execute()
            if response.data:
                return response.data[0]
            return {}
        except Exception as e:
            # 테이블이 없는 경우 기본값 반환
            return {"approved": False, "is_admin": False}

    def is_user_approved(self, user_id: str) -> bool:
        """사용자 승인 상태 확인"""
        user_data = self.get_user_data(user_id)
        return user_data.get("approved", False)

    def is_admin(self, user_id: str) -> bool:
        """관리자 권한 확인"""
        # 관리자 우회 ID인 경우 자동으로 관리자 권한 부여
        if user_id == 'admin_bypass':
            return True

        user_data = self.get_user_data(user_id)
        return user_data.get("is_admin", False)

    def get_current_user(self):
        """현재 로그인된 사용자 정보"""
        try:
            return self.supabase.auth.get_user()
        except Exception:
            return None

    def logout(self):
        """로그아웃"""
        try:
            self.supabase.auth.sign_out()
            return True
        except Exception:
            return False