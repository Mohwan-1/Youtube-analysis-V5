import sys
import os
from cx_Freeze import setup, Executable

# 빌드 옵션
build_exe_options = {
    "build_exe": "dist",
    "packages": [
        "PySide6", 
        "googleapiclient", 
        "pandas", 
        "openpyxl",
        "aiohttp",
        "isodate",
        "requests"
    ],
    "include_files": [
        "android-icon-48x48.png",
        "white@2x.png"
    ],
    "excludes": [
        "tkinter",
        "matplotlib",
        "numpy.testing",
        "scipy",
        "IPython"
    ],
    "optimize": 2
}

# 실행 파일 설정
base = None
if sys.platform == "win32":
    base = "Win32GUI"  # GUI 애플리케이션으로 설정 (콘솔 창 숨김)

executables = [
    Executable(
        "main.py",
        base=base,
        target_name="시돈띵의YouTubeHotFinder.exe",
        icon="android-icon-48x48.png"
    )
]

setup(
    name="시돈띵의 YouTube Hot Finder",
    version="1.0.0",
    description="시돈띵의 YouTube 트렌딩 키워드 분석기",
    options={"build_exe": build_exe_options},
    executables=executables
)