from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTabWidget, QWidget, QMessageBox, QCheckBox
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from supabase_config import AuthManager

class AuthDialog(QDialog):
    """로그인/회원가입 다이얼로그"""
    login_success = Signal(dict)  # 로그인 성공 시 사용자 데이터 전송

    def __init__(self, parent=None):
        super().__init__(parent)
        self.auth_manager = AuthManager()
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("시돈띵의 YouTube Hot Finder - 로그인")
        self.setFixedSize(500, 550)
        self.setModal(True)

        # 메인 레이아웃
        layout = QVBoxLayout(self)

        # 제목
        title_label = QLabel("시돈띵의 YouTube Hot Finder")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # 탭 위젯
        self.tab_widget = QTabWidget()
        layout.addWidget(self.tab_widget)

        # 로그인 탭
        self.setup_login_tab()

        # 회원가입 탭
        self.setup_register_tab()

        # 스타일 설정
        self.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                color: #000000;
            }
            QLabel {
                color: #000000;
                font-size: 14px;
                font-weight: bold;
            }
            QLineEdit {
                padding: 12px;
                border: 2px solid #ddd;
                border-radius: 4px;
                font-size: 16px;
                background-color: #ffffff;
                color: #000000;
                font-weight: normal;
                min-height: 20px;
            }
            QLineEdit::placeholder {
                color: #666666;
            }
            QLineEdit:focus {
                border-color: #4CAF50;
            }
            QPushButton {
                padding: 15px;
                border: none;
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
                background-color: #4CAF50;
                color: #ffffff;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #3d8b40;
            }
            QTabWidget::pane {
                border: 1px solid #ddd;
                background-color: #ffffff;
            }
            QTabWidget QWidget {
                background-color: #ffffff;
                color: #000000;
            }
            QTabBar::tab {
                background-color: #e9e9e9;
                padding: 8px 16px;
                margin-right: 2px;
                color: #000000;
                font-weight: bold;
            }
            QTabBar::tab:selected {
                background-color: #ffffff;
                border-bottom: 2px solid #4CAF50;
                color: #000000;
            }
            QCheckBox {
                color: #000000;
                font-size: 14px;
                font-weight: bold;
            }
        """)

    def setup_login_tab(self):
        """로그인 탭 설정"""
        login_widget = QWidget()
        layout = QVBoxLayout(login_widget)
        layout.setSpacing(8)
        layout.setContentsMargins(30, 30, 30, 30)

        # 이메일 입력
        email_label = QLabel("이메일:")
        email_label.setStyleSheet("margin-bottom: 5px;")
        layout.addWidget(email_label)
        self.login_email = QLineEdit()
        self.login_email.setPlaceholderText("이메일을 입력하세요")
        layout.addWidget(self.login_email)

        # 간격 추가
        layout.addSpacing(15)

        # 패스워드 입력
        password_label = QLabel("비밀번호:")
        password_label.setStyleSheet("margin-bottom: 5px;")
        layout.addWidget(password_label)
        self.login_password = QLineEdit()
        self.login_password.setPlaceholderText("비밀번호를 입력하세요")
        self.login_password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.login_password)

        # 간격 추가
        layout.addSpacing(20)

        # 로그인 버튼
        login_btn = QPushButton("로그인")
        login_btn.clicked.connect(self.handle_login)
        layout.addWidget(login_btn)

        # 게스트 모드 버튼
        guest_btn = QPushButton("게스트 모드로 계속")
        guest_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                padding: 15px;
                border: none;
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        guest_btn.clicked.connect(self.handle_guest_mode)
        layout.addWidget(guest_btn)

        # Enter 키로 로그인
        self.login_password.returnPressed.connect(self.handle_login)

        self.tab_widget.addTab(login_widget, "로그인")

    def setup_register_tab(self):
        """회원가입 탭 설정"""
        register_widget = QWidget()
        layout = QVBoxLayout(register_widget)
        layout.setSpacing(8)  # 전체 간격 줄임
        layout.setContentsMargins(30, 30, 30, 30)

        # 이름 입력
        name_label = QLabel("이름:")
        name_label.setStyleSheet("margin-bottom: 5px;")
        layout.addWidget(name_label)
        self.register_name = QLineEdit()
        self.register_name.setPlaceholderText("이름을 입력하세요")
        layout.addWidget(self.register_name)

        # 간격 추가
        layout.addSpacing(10)

        # 이메일 입력
        email_label = QLabel("이메일:")
        email_label.setStyleSheet("margin-bottom: 5px;")
        layout.addWidget(email_label)
        self.register_email = QLineEdit()
        self.register_email.setPlaceholderText("이메일을 입력하세요")
        layout.addWidget(self.register_email)

        # 간격 추가
        layout.addSpacing(10)

        # 패스워드 입력
        password_label = QLabel("비밀번호:")
        password_label.setStyleSheet("margin-bottom: 5px;")
        layout.addWidget(password_label)
        self.register_password = QLineEdit()
        self.register_password.setPlaceholderText("비밀번호를 입력하세요 (6자 이상)")
        self.register_password.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.register_password)

        # 간격 추가
        layout.addSpacing(15)

        # 약관 동의
        self.terms_checkbox = QCheckBox("  이용약관에 동의합니다")
        self.terms_checkbox.setStyleSheet("""
            QCheckBox {
                color: #000000;
                font-size: 16px;
                font-weight: bold;
                padding: 10px;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 20px;
                height: 20px;
                border: 2px solid #4CAF50;
                border-radius: 4px;
                background-color: #ffffff;
            }
            QCheckBox::indicator:checked {
                background-color: #4CAF50;
                border-color: #4CAF50;
            }
            QCheckBox::indicator:hover {
                border-color: #45a049;
                background-color: #f0f8f0;
            }
            QCheckBox::indicator:checked:hover {
                background-color: #45a049;
            }
        """)
        layout.addWidget(self.terms_checkbox)

        # 간격 추가
        layout.addSpacing(15)

        # 회원가입 버튼
        register_btn = QPushButton("회원가입")
        register_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: #ffffff;
                padding: 15px;
                border: none;
                border-radius: 4px;
                font-size: 16px;
                font-weight: bold;
                min-height: 20px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        register_btn.clicked.connect(self.handle_register)
        layout.addWidget(register_btn)

        self.tab_widget.addTab(register_widget, "회원가입")

    def handle_login(self):
        """로그인 처리"""
        email = self.login_email.text().strip()
        password = self.login_password.text()

        if not email or not password:
            QMessageBox.warning(self, "경고", "이메일과 비밀번호를 모두 입력해주세요.")
            return

        # 로그인 시도
        result = self.auth_manager.login_user(email, password)

        if result["success"]:
            user_data = result["data"]
            self.login_success.emit(user_data)
            self.accept()
        else:
            error_message = result["error"]

            # 친화적인 오류 메시지로 변환
            if "Invalid login credentials" in str(error_message):
                friendly_message = (
                    "이메일 또는 비밀번호가 올바르지 않습니다.\n\n"
                    "다음을 확인해주세요:\n"
                    "1. 이메일 주소가 정확한지 확인\n"
                    "2. 비밀번호가 정확한지 확인\n"
                    "3. 계정이 생성되었는지 확인\n\n"
                    "또는 '게스트 모드로 계속' 버튼을 사용하세요."
                )
            elif "Email signups are disabled" in str(error_message):
                friendly_message = (
                    "현재 이메일 로그인이 비활성화되어 있습니다.\n\n"
                    "'게스트 모드로 계속' 버튼을 사용하세요."
                )
            elif "email not confirmed" in str(error_message).lower():
                friendly_message = (
                    "이메일이 확인되지 않았습니다.\n\n"
                    "해결 방법:\n"
                    "1. Supabase 대시보드 → Authentication → Settings\n"
                    "2. 'Enable email confirmations' 를 OFF로 설정\n"
                    "3. 또는 이메일 확인 링크를 클릭\n\n"
                    "또는 '게스트 모드로 계속' 버튼을 사용하세요."
                )
            elif "승인되지 않았습니다" in str(error_message):
                friendly_message = "계정이 아직 승인되지 않았습니다.\n관리자의 승인을 기다려주세요."
            else:
                friendly_message = f"로그인 중 오류가 발생했습니다:\n{error_message}"

            QMessageBox.critical(self, "로그인 실패", friendly_message)

    def handle_register(self):
        """회원가입 처리"""
        name = self.register_name.text().strip()
        email = self.register_email.text().strip()
        password = self.register_password.text()

        # 입력값 검증
        if not name or not email or not password:
            QMessageBox.warning(self, "경고", "모든 필드를 입력해주세요.")
            return

        if len(password) < 6:
            QMessageBox.warning(self, "경고", "비밀번호는 6자 이상이어야 합니다.")
            return

        if not self.terms_checkbox.isChecked():
            QMessageBox.warning(self, "경고", "이용약관에 동의해주세요.")
            return

        # 회원가입 시도
        result = self.auth_manager.register_user(email, password, name)

        if result["success"]:
            QMessageBox.information(
                self,
                "회원가입 성공",
                "회원가입이 완료되었습니다.\n관리자의 승인을 기다려주세요.\n승인 후 로그인할 수 있습니다."
            )
            # 로그인 탭으로 전환
            self.tab_widget.setCurrentIndex(0)
            self.login_email.setText(email)
            # 입력 필드 초기화
            self.register_name.clear()
            self.register_email.clear()
            self.register_password.clear()
            self.terms_checkbox.setChecked(False)
        else:
            error_message = result["error"]

            # 친화적인 오류 메시지로 변환
            if "Email signups are disabled" in str(error_message):
                friendly_message = (
                    "현재 이메일 회원가입이 비활성화되어 있습니다.\n\n"
                    "해결 방법:\n"
                    "1. Supabase 대시보드 → Authentication → Providers\n"
                    "2. Email 섹션에서 'Enable email provider' 를 ON으로 설정\n"
                    "3. 'Confirm email' 은 OFF로 설정\n\n"
                    "또는 '게스트 모드로 계속' 버튼을 사용하세요."
                )
            elif "Invalid email" in str(error_message):
                friendly_message = "올바른 이메일 주소를 입력해주세요."
            elif "Password should be at least 6 characters" in str(error_message):
                friendly_message = "비밀번호는 6자 이상이어야 합니다."
            elif "email not confirmed" in str(error_message).lower():
                friendly_message = (
                    "이메일이 확인되지 않았습니다.\n\n"
                    "해결 방법:\n"
                    "1. Supabase 대시보드 → Authentication → Settings\n"
                    "2. 'Enable email confirmations' 를 OFF로 설정\n\n"
                    "또는 '게스트 모드로 계속' 버튼을 사용하세요."
                )
            else:
                friendly_message = f"회원가입 중 오류가 발생했습니다:\n{error_message}"

            QMessageBox.critical(self, "회원가입 실패", friendly_message)

    def handle_guest_mode(self):
        """게스트 모드로 계속"""
        # 가짜 사용자 데이터 생성
        guest_data = {
            "user": type('obj', (object,), {
                'id': 'guest',
                'email': 'guest@local'
            })()
        }
        self.login_success.emit(guest_data)
        self.accept()