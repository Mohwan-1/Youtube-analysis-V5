@echo off
echo YouTube Hot Finder 빌드 시작...

REM 가상환경 생성 (없는 경우에만)
if not exist "venv" (
    echo 가상환경 생성 중...
    python -m venv venv
)

REM 가상환경 활성화
echo 가상환경 활성화...
call venv\Scripts\activate.bat

REM 의존성 설치
echo 의존성 설치 중...
pip install -r build_requirements.txt

REM 기존 빌드 폴더 정리
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

REM PyInstaller로 실행 파일 빌드
echo 실행 파일 빌드 중...
pyinstaller --onefile --windowed --icon=android-icon-48x48.png --add-data "android-icon-48x48.png;." --add-data "white@2x.png;." --name YouTubeHotFinder main.py

echo 빌드 완료!
if exist "dist\YouTubeHotFinder.exe" (
    echo 실행 파일이 성공적으로 생성되었습니다: dist\YouTubeHotFinder.exe
) else (
    echo 실행 파일 생성에 실패했습니다.
    echo 오류 로그를 확인하세요.
)

pause