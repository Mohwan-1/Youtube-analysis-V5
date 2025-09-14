@echo off
echo YouTube Hot Finder 실행...

REM 의존성이 설치되지 않은 경우 설치
if not exist "venv" (
    echo 가상환경이 없습니다. 설치 중...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate.bat
)

REM 애플리케이션 실행
python main.py