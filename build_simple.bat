@echo off
echo 간단한 빌드 스크립트 실행...

REM 현재 디렉토리 확인
echo 현재 디렉토리: %CD%

REM Python 버전 확인
python --version

REM PyInstaller 설치 확인
pip install pyinstaller

REM 단순 빌드 (onefile 없이)
echo PyInstaller로 빌드 중...
pyinstaller --windowed --icon=android-icon-48x48.png --add-data "android-icon-48x48.png;." --add-data "white@2x.png;." --distpath dist --workpath build --specpath . --name YouTubeHotFinder main.py

echo 빌드 완료!
dir dist
pause