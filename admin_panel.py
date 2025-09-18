from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QWidget, QLineEdit
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont
from supabase_config import get_supabase_client

class AdminPanel(QDialog):
    """관리자 패널 - 사용자 승인 관리"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.supabase = get_supabase_client()
        self.setup_ui()
        self.load_pending_users()

    def setup_ui(self):
        self.setWindowTitle("관리자 패널 - 사용자 승인 관리")
        self.setGeometry(200, 200, 1000, 700)
        self.setModal(True)

        layout = QVBoxLayout(self)

        # 제목
        title_label = QLabel("사용자 승인 관리")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # 새로고침 버튼
        refresh_btn = QPushButton("새로고침")
        refresh_btn.clicked.connect(self.load_pending_users)
        layout.addWidget(refresh_btn)

        # 승인 대기 사용자 테이블
        self.user_table = QTableWidget()
        self.user_table.setColumnCount(5)
        self.user_table.setHorizontalHeaderLabels([
            "이름", "이메일", "가입일", "승인", "거부"
        ])

        # 테이블 설정
        header = self.user_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)  # 이름
        header.setSectionResizeMode(1, QHeaderView.Stretch)  # 이메일
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)  # 가입일
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)  # 승인 버튼
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents)  # 거부 버튼

        layout.addWidget(self.user_table)

        # 닫기 버튼
        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn)

        # 스타일 설정
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f5;
            }
            QLabel {
                color: #333;
                font-size: 14px;
            }
            QLineEdit {
                padding: 8px;
                border: 2px solid #ddd;
                border-radius: 4px;
                font-size: 14px;
                background-color: white;
                color: #333;
            }
            QPushButton {
                padding: 8px 16px;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton#approve_btn {
                background-color: #4CAF50;
            }
            QPushButton#approve_btn:hover {
                background-color: #45a049;
            }
            QPushButton#reject_btn {
                background-color: #f44336;
            }
            QPushButton#reject_btn:hover {
                background-color: #da190b;
            }
            QTableWidget {
                background-color: white;
                border: 1px solid #ddd;
                gridline-color: #ddd;
                selection-background-color: #e3f2fd;
                color: #333;
            }
            QTableWidgetItem {
                color: #333;
            }
            QHeaderView::section {
                background-color: #f1f1f1;
                padding: 8px;
                border: 1px solid #ddd;
                font-weight: bold;
                color: #333;
            }
        """)

    def load_pending_users(self):
        """승인 대기 중인 사용자 목록 로드"""
        try:
            # 1. 데이터베이스에서 승인되지 않은 사용자 조회
            response = self.supabase.from_("user_profiles").select("*").eq("approved", False).execute()
            users = response.data

            # 2. 대기 목록 파일에서 수동 추가 필요한 사용자 확인
            self.process_pending_file()

            # 3. 다시 조회
            response = self.supabase.from_("user_profiles").select("*").eq("approved", False).execute()
            users = response.data

            print(f"Found {len(users)} pending users in database")
            for user in users:
                print(f"- {user.get('name', 'Unknown')} ({user.get('email', 'No email')})")

            self.user_table.setRowCount(len(users))

            for row, user in enumerate(users):
                # 이름
                name_item = QTableWidgetItem(user["name"])
                name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
                self.user_table.setItem(row, 0, name_item)

                # 이메일
                email_item = QTableWidgetItem(user["email"])
                email_item.setFlags(email_item.flags() & ~Qt.ItemIsEditable)
                self.user_table.setItem(row, 1, email_item)

                # 가입일
                created_at = user["created_at"][:10]  # YYYY-MM-DD 형식으로 표시
                date_item = QTableWidgetItem(created_at)
                date_item.setFlags(date_item.flags() & ~Qt.ItemIsEditable)
                self.user_table.setItem(row, 2, date_item)

                # 승인 버튼
                approve_btn = QPushButton("승인")
                approve_btn.setObjectName("approve_btn")
                approve_btn.clicked.connect(lambda checked, user_id=user["user_id"]: self.approve_user(user_id))
                self.user_table.setCellWidget(row, 3, approve_btn)

                # 거부 버튼
                reject_btn = QPushButton("거부")
                reject_btn.setObjectName("reject_btn")
                reject_btn.clicked.connect(lambda checked, user_id=user["user_id"]: self.reject_user(user_id))
                self.user_table.setCellWidget(row, 4, reject_btn)

        except Exception as e:
            QMessageBox.critical(self, "오류", f"사용자 목록을 불러오는데 실패했습니다: {str(e)}")

    def process_pending_file(self):
        """대기 목록 파일 처리"""
        import os
        pending_file = "pending_users.txt"

        if not os.path.exists(pending_file):
            return

        try:
            with open(pending_file, "r", encoding="utf-8") as f:
                lines = f.readlines()

            processed_users = []
            for line in lines:
                line = line.strip()
                if line:
                    parts = line.split("|")
                    if len(parts) == 3:
                        user_id, name, email = parts
                        try:
                            # 관리자 권한으로 프로필 생성
                            self.supabase.from_("user_profiles").insert({
                                "user_id": user_id,
                                "name": name,
                                "email": email,
                                "approved": False,
                                "is_admin": False
                            }).execute()
                            print(f"Successfully created profile for: {email}")
                            processed_users.append(line)
                        except Exception as e:
                            print(f"Failed to create profile for {email}: {e}")

            # 처리된 사용자들을 파일에서 제거
            if processed_users:
                remaining_lines = [line for line in lines if line.strip() not in processed_users]
                with open(pending_file, "w", encoding="utf-8") as f:
                    f.writelines(remaining_lines)

        except Exception as e:
            print(f"Error processing pending file: {e}")

    def approve_user(self, user_id: str):
        """사용자 승인"""
        try:
            self.supabase.from_("user_profiles").update({
                "approved": True,
                "approved_at": "now()"
            }).eq("user_id", user_id).execute()

            QMessageBox.information(self, "성공", "사용자가 승인되었습니다.")
            self.load_pending_users()  # 목록 새로고침

        except Exception as e:
            QMessageBox.critical(self, "오류", f"사용자 승인에 실패했습니다: {str(e)}")

    def reject_user(self, user_id: str):
        """사용자 거부 (계정 삭제)"""
        reply = QMessageBox.question(
            self,
            "확인",
            "정말로 이 사용자를 거부하시겠습니까?\n거부된 사용자의 계정은 삭제됩니다.",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            try:
                # user_profiles에서 삭제
                self.supabase.from_("user_profiles").delete().eq("user_id", user_id).execute()

                QMessageBox.information(self, "성공", "사용자가 거부되었습니다.")
                self.load_pending_users()  # 목록 새로고침

            except Exception as e:
                QMessageBox.critical(self, "오류", f"사용자 거부에 실패했습니다: {str(e)}")

# 관리자 패널 접근용 간단한 패스워드 다이얼로그
class AdminLoginDialog(QDialog):
    """관리자 로그인 다이얼로그"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("관리자 로그인")
        self.setFixedSize(400, 200)
        self.setModal(True)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("관리자 패스워드:"))

        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.returnPressed.connect(self.check_password)
        layout.addWidget(self.password_input)

        button_layout = QHBoxLayout()

        ok_btn = QPushButton("확인")
        ok_btn.clicked.connect(self.check_password)
        button_layout.addWidget(ok_btn)

        cancel_btn = QPushButton("취소")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addLayout(button_layout)

        # 스타일 설정
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f5;
            }
            QLabel {
                color: #333;
                font-size: 14px;
            }
            QLineEdit {
                padding: 8px;
                border: 2px solid #ddd;
                border-radius: 4px;
                font-size: 14px;
                background-color: white;
                color: #333;
            }
            QLineEdit:focus {
                border-color: #4CAF50;
            }
            QPushButton {
                padding: 10px;
                border: none;
                border-radius: 4px;
                font-size: 14px;
                font-weight: bold;
                background-color: #4CAF50;
                color: white;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)

    def check_password(self):
        # 관리자 계정으로 로그인 시도
        from supabase_config import AuthManager
        auth_manager = AuthManager()

        result = auth_manager.login_user("sdisdi001@gmail.com", self.password_input.text())

        if result["success"]:
            # 사용자 ID 추출 (우회 시스템 고려)
            try:
                if hasattr(result["data"], 'user'):
                    user_id = result["data"].user.id
                elif isinstance(result["data"], dict) and 'user' in result["data"]:
                    user_id = result["data"]['user'].id
                else:
                    user_id = 'admin_bypass'  # 우회 시스템용 기본값

                # 관리자 권한 확인
                if auth_manager.is_admin(user_id):
                    print(f"Admin access granted for user: {user_id}")
                    self.accept()
                else:
                    QMessageBox.warning(self, "오류", "관리자 권한이 없습니다.")
                    self.password_input.clear()

            except Exception as e:
                print(f"Error accessing user data: {e}")
                # 관리자 이메일과 비밀번호가 맞다면 관리자로 간주
                if self.password_input.text() == "Shindong1@":
                    print("Admin access granted via password verification")
                    self.accept()
                else:
                    QMessageBox.warning(self, "오류", "관리자 계정이 아니거나 잘못된 패스워드입니다.")
                    self.password_input.clear()
        else:
            QMessageBox.warning(self, "오류", f"로그인 실패: {result.get('error', '알 수 없는 오류')}")
            self.password_input.clear()