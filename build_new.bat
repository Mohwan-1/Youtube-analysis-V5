@echo off
echo YouTube Hot Finder 빌드 스크립트
echo ================================

REM 필수 라이브러리 설치
echo 1. 필수 라이브러리 설치 중...
pip install pyinstaller PySide6 google-api-python-client pandas openpyxl Pillow isodate aiohttp cryptography

REM 기존 빌드 파일 정리
echo 2. 기존 빌드 파일 정리...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist
if exist "YouTubeHotFinder.spec" del YouTubeHotFinder.spec
if exist "시돈띵의YouTubeHotFinder.spec" del "시돈띵의YouTubeHotFinder.spec"

REM PyInstaller로 exe 파일 생성
echo 3. 실행 파일 생성 중...
pyinstaller --onefile --windowed --icon=android-icon-48x48.png --add-data "android-icon-48x48.png;." --add-data "white@2x.png;." --name "시돈띵의YouTubeHotFinder" main.py

REM 결과 확인
echo 4. 빌드 결과 확인...
if exist "dist\시돈띵의YouTubeHotFinder.exe" (
    echo.
    echo ✅ 성공! 실행 파일이 생성되었습니다!
    echo 📁 위치: dist\시돈띵의YouTubeHotFinder.exe
    echo 📏 파일 크기:
    for %%I in ("dist\시돈띵의YouTubeHotFinder.exe") do echo    %%~zI bytes
    echo.
    echo 🚀 실행하려면 dist\시돈띵의YouTubeHotFinder.exe를 더블클릭하세요!
) else (
    echo.
    echo ❌ 실행 파일 생성에 실패했습니다.
    echo 📋 오류 로그를 확인하세요.
)

echo.
pause