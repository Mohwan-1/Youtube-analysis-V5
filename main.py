import sys
import json
import os
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import asyncio
import aiohttp
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QComboBox, QSlider, QCheckBox,
    QTableWidget, QTableWidgetItem, QSpinBox, QDoubleSpinBox,
    QProgressBar, QTextEdit, QSplitter, QGroupBox, QMessageBox,
    QFileDialog, QHeaderView, QTabWidget, QToolTip, QDialog, 
    QListWidget, QListWidgetItem, QScrollArea, QTextBrowser, QPlainTextEdit
)
from PySide6.QtCore import Qt, QThread, QTimer, Signal, QSettings, QUrl, QTimer, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QIcon, QPixmap, QFont, QDesktopServices, QColor, QCursor, QPainter, QPen
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import isodate
import requests
import base64
from cryptography.fernet import Fernet
import hashlib

class ThumbnailTooltip(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.ToolTip)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("""
            QLabel {
                background-color: rgba(50, 50, 50, 240);
                border: 2px solid #666;
                border-radius: 8px;
                padding: 5px;
            }
        """)
        self.network_manager = QNetworkAccessManager()
        self.network_manager.finished.connect(self.on_image_loaded)
        
    def show_thumbnail(self, thumbnail_url, position):
        if thumbnail_url:
            self.move(position)
            self.setText("썸네일 로딩 중...")
            self.resize(400, 300)
            self.show()
            
            request = QNetworkRequest(QUrl(thumbnail_url))
            self.network_manager.get(request)
        
    def on_image_loaded(self, reply: QNetworkReply):
        if reply.error() == QNetworkReply.NoError:
            image_data = reply.readAll()
            pixmap = QPixmap()
            if pixmap.loadFromData(image_data):
                scaled_pixmap = pixmap.scaled(400, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.setPixmap(scaled_pixmap)
                self.resize(scaled_pixmap.size())
        else:
            self.setText("썸네일 로드 실패")
        reply.deleteLater()

class LoadingWidget(QWidget):
    """회전하는 원형 로딩 애니메이션 위젯"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(100, 100)
        self._rotation_angle = 0

        # QTimer 기반 애니메이션 (더 안정적)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_rotation)
        self.timer.setInterval(50)  # 50ms마다 업데이트 (부드러운 애니메이션)

        # 반투명 배경
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(255, 255, 255, 200);
                border-radius: 50px;
            }
        """)

    def update_rotation(self):
        """회전 각도 업데이트"""
        self._rotation_angle = (self._rotation_angle + 10) % 360
        self.update()

    def start_animation(self):
        """애니메이션 시작"""
        self.timer.start()
        self.show()

    def stop_animation(self):
        """애니메이션 중지"""
        self.timer.stop()
        self.hide()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # 중심점
        center_x = self.width() // 2
        center_y = self.height() // 2

        # 회전 설정
        painter.translate(center_x, center_y)
        painter.rotate(self._rotation_angle)

        # 원형 로딩 바 그리기
        pen = QPen(QColor(33, 150, 243), 6)  # 파란색 펜
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)

        # 부분 원호 그리기 (270도)
        rect = (-30, -30, 60, 60)
        painter.drawArc(*rect, 0, 270 * 16)  # 16분의 1도 단위

        painter.end()

class LoadingOverlay(QWidget):
    """전체 화면을 덮는 로딩 오버레이"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowFlags(Qt.FramelessWindowHint)

        # 레이아웃 설정
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        # 로딩 위젯
        self.loading_widget = LoadingWidget()
        layout.addWidget(self.loading_widget, alignment=Qt.AlignCenter)

        # 로딩 텍스트
        self.loading_label = QLabel("처리 중...")
        self.loading_label.setAlignment(Qt.AlignCenter)
        self.loading_label.setStyleSheet("""
            QLabel {
                color: #2196F3;
                font-size: 16px;
                font-weight: bold;
                background-color: rgba(255, 255, 255, 200);
                padding: 10px;
                border-radius: 5px;
                margin-top: 10px;
            }
        """)
        layout.addWidget(self.loading_label, alignment=Qt.AlignCenter)

        # 반투명 배경
        self.setStyleSheet("""
            QWidget {
                background-color: rgba(0, 0, 0, 100);
            }
        """)

    def show_loading(self, message="처리 중..."):
        """로딩 오버레이 표시"""
        self.loading_label.setText(message)
        if self.parent():
            self.resize(self.parent().size())
        self.loading_widget.start_animation()
        self.show()
        self.raise_()  # 맨 앞으로 가져오기

    def hide_loading(self):
        """로딩 오버레이 숨기기"""
        self.loading_widget.stop_animation()
        self.hide()

    def resizeEvent(self, event):
        """부모 위젯 크기 변경 시 오버레이도 함께 크기 조정"""
        if self.parent():
            self.resize(self.parent().size())
        super().resizeEvent(event)

class APIKeyManager:
    """API 키와 채널 ID 목록 암호화/복호화 관리 클래스 (윈도우 레지스트리 기반)"""
    
    REG_KEY_PATH = r"HKEY_CURRENT_USER\Software\YouTubeHotFinder"
    REG_VALUE_NAME = "config_data"
    
    @staticmethod
    def _get_registry_handle():
        """레지스트리 핸들 생성"""
        import winreg
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\YouTubeHotFinder", 0, winreg.KEY_ALL_ACCESS)
            return key
        except WindowsError:
            try:
                key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\YouTubeHotFinder")
                return key
            except Exception:
                return None
    
    @staticmethod
    def _get_machine_key():
        """머신 고유 키 생성"""
        import platform
        machine_info = f"{platform.node()}{platform.machine()}{platform.processor()}"
        return hashlib.sha256(machine_info.encode()).digest()[:32]
    
    @staticmethod
    def save_config(api_key: str, channel_ids: List[str] = None, my_channel_url: str = '',
                   translate_api_key: str = '', gemini_api_key: str = '') -> bool:
        """API 키들, 채널 ID 목록, 내 채널 URL을 암호화하여 레지스트리에 저장"""
        import winreg
        try:
            config_data = {
                'api_key': api_key,
                'channel_ids': channel_ids or [],
                'my_channel_url': my_channel_url,
                'translate_api_key': translate_api_key,
                'gemini_api_key': gemini_api_key
            }
            
            machine_key = APIKeyManager._get_machine_key()
            fernet_key = base64.urlsafe_b64encode(machine_key)
            fernet = Fernet(fernet_key)
            
            json_data = json.dumps(config_data)
            encrypted = fernet.encrypt(json_data.encode())
            encrypted_b64 = base64.b64encode(encrypted).decode()
            
            key = APIKeyManager._get_registry_handle()
            if key is None:
                return False
            
            try:
                winreg.SetValueEx(key, APIKeyManager.REG_VALUE_NAME, 0, winreg.REG_SZ, encrypted_b64)
                return True
            finally:
                winreg.CloseKey(key)
        except Exception:
            return False
    
    @staticmethod
    def load_config() -> Dict:
        """레지스트리에서 API 키와 채널 ID 목록을 복호화하여 로드"""
        import winreg
        try:
            key = APIKeyManager._get_registry_handle()
            if key is None:
                return {'api_key': '', 'channel_ids': [], 'my_channel_url': ''}
            
            try:
                encrypted_b64, _ = winreg.QueryValueEx(key, APIKeyManager.REG_VALUE_NAME)
                encrypted_data = base64.b64decode(encrypted_b64.encode())
            except WindowsError:
                return {'api_key': '', 'channel_ids': [], 'my_channel_url': '', 'translate_api_key': '', 'gemini_api_key': ''}
            finally:
                winreg.CloseKey(key)
            
            machine_key = APIKeyManager._get_machine_key()
            fernet_key = base64.urlsafe_b64encode(machine_key)
            fernet = Fernet(fernet_key)
            
            try:
                decrypted = fernet.decrypt(encrypted_data)
                config_data = json.loads(decrypted.decode())
                if 'my_channel_url' not in config_data:
                    config_data['my_channel_url'] = ''
                if 'channel_ids' not in config_data:
                    config_data['channel_ids'] = []
                if 'translate_api_key' not in config_data:
                    config_data['translate_api_key'] = ''
                if 'gemini_api_key' not in config_data:
                    config_data['gemini_api_key'] = ''
                return config_data
            except (json.JSONDecodeError, UnicodeDecodeError):
                decrypted = fernet.decrypt(encrypted_data)
                api_key = decrypted.decode()
                return {'api_key': api_key, 'channel_ids': [], 'my_channel_url': '', 'translate_api_key': '', 'gemini_api_key': ''}
        except Exception:
            return {'api_key': '', 'channel_ids': [], 'my_channel_url': '', 'translate_api_key': '', 'gemini_api_key': ''}
    
    @staticmethod
    def save_api_key(api_key: str) -> bool:
        """API 키만 저장 (기존 설정 유지)"""
        config = APIKeyManager.load_config()
        return APIKeyManager.save_config(
            api_key,
            config.get('channel_ids', []),
            config.get('my_channel_url', ''),
            config.get('translate_api_key', ''),
            config.get('gemini_api_key', '')
        )
    
    @staticmethod
    def load_api_key() -> str:
        """API 키만 로드"""
        config = APIKeyManager.load_config()
        return config.get('api_key', '')
    
    @staticmethod
    def save_channel_ids(channel_ids: List[str]) -> bool:
        """채널 ID 목록만 저장 (기존 설정 유지)"""
        config = APIKeyManager.load_config()
        return APIKeyManager.save_config(
            config.get('api_key', ''),
            channel_ids,
            config.get('my_channel_url', ''),
            config.get('translate_api_key', ''),
            config.get('gemini_api_key', '')
        )
    
    @staticmethod
    def load_channel_ids() -> List[str]:
        """채널 ID 목록만 로드"""
        config = APIKeyManager.load_config()
        return config.get('channel_ids', [])
    
    @staticmethod
    def save_my_channel_url(my_channel_url: str) -> bool:
        """내 채널 URL만 저장 (기존 설정 유지)"""
        config = APIKeyManager.load_config()
        return APIKeyManager.save_config(
            config.get('api_key', ''),
            config.get('channel_ids', []),
            my_channel_url,
            config.get('translate_api_key', ''),
            config.get('gemini_api_key', '')
        )
    
    @staticmethod
    def load_my_channel_url() -> str:
        """내 채널 URL만 로드"""
        config = APIKeyManager.load_config()
        return config.get('my_channel_url', '')

    @staticmethod
    def save_translate_api_key(translate_api_key: str) -> bool:
        """구글 번역 API 키만 저장 (기존 설정 유지)"""
        config = APIKeyManager.load_config()
        return APIKeyManager.save_config(
            config.get('api_key', ''),
            config.get('channel_ids', []),
            config.get('my_channel_url', ''),
            translate_api_key,
            config.get('gemini_api_key', '')
        )

    @staticmethod
    def load_translate_api_key() -> str:
        """구글 번역 API 키만 로드"""
        config = APIKeyManager.load_config()
        return config.get('translate_api_key', '')

    @staticmethod
    def save_gemini_api_key(gemini_api_key: str) -> bool:
        """제미나이 API 키만 저장 (기존 설정 유지)"""
        config = APIKeyManager.load_config()
        return APIKeyManager.save_config(
            config.get('api_key', ''),
            config.get('channel_ids', []),
            config.get('my_channel_url', ''),
            config.get('translate_api_key', ''),
            gemini_api_key
        )

    @staticmethod
    def load_gemini_api_key() -> str:
        """제미나이 API 키만 로드"""
        config = APIKeyManager.load_config()
        return config.get('gemini_api_key', '')
    
    @staticmethod
    def delete_config() -> bool:
        """저장된 레지스트리 설정 삭제"""
        import winreg
        try:
            key = APIKeyManager._get_registry_handle()
            if key is None:
                return False
            
            try:
                winreg.DeleteValue(key, APIKeyManager.REG_VALUE_NAME)
                return True
            except WindowsError:
                return True
            finally:
                winreg.CloseKey(key)
        except Exception:
            return False
    
    @staticmethod
    def delete_api_key() -> bool:
        """저장된 API 키 파일 삭제 (하위 호환성)"""
        return APIKeyManager.delete_config()
    
    @staticmethod
    def obfuscate_key_display(api_key: str) -> str:
        """API 키를 화면에 표시할 때 난독화"""
        if not api_key:
            return "미설정"
        if len(api_key) <= 8:
            return "*" * len(api_key)
        return api_key[:4] + "*" * (len(api_key) - 8) + api_key[-4:]

    @staticmethod
    def save_onboarding_skip_setting(skip_onboarding: bool) -> bool:
        """온보딩 스킵 설정 저장"""
        try:
            config = APIKeyManager._load_config()
            config['skip_onboarding'] = skip_onboarding
            APIKeyManager._save_config(config)
            return True
        except Exception:
            return False

    @staticmethod
    def should_show_onboarding() -> bool:
        """온보딩을 표시해야 하는지 확인"""
        try:
            config = APIKeyManager._load_config()
            skip_onboarding = config.get('skip_onboarding', False)
            return not skip_onboarding
        except Exception:
            return True

class YouTubeAnalyzer:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.youtube = build('youtube', 'v3', developerKey=api_key)
        
    def get_quota_usage(self) -> Dict:
        """API 할당량 사용량 확인 (추정치)"""
        try:
            # 가장 저렴한 비용의 API 호출로 테스트 (1 unit)
            # 인기 있는 채널 ID를 사용하여 테스트
            response = self.youtube.channels().list(
                part='snippet',
                id='UC_x5XG1OV2P6uZZ5FSM9Ttw',  # Google Developers 채널
                maxResults=1
            ).execute()
            
            # API 호출이 성공하면 키가 유효함
            return {
                'available': True,
                'estimated_remaining': 'Unknown',  # 실제 할당량은 알 수 없음
                'status': 'active'
            }
        except HttpError as e:
            if e.resp.status == 403:
                error_details = str(e).lower()
                if 'quotaexceeded' in error_details or 'quota' in error_details:
                    return {
                        'available': False,
                        'estimated_remaining': 0,
                        'status': 'quota_exceeded'
                    }
                elif 'api' in error_details and 'key' in error_details:
                    return {
                        'available': False,
                        'estimated_remaining': 0,
                        'status': 'invalid_key'
                    }
                else:
                    return {
                        'available': False,
                        'estimated_remaining': 0,
                        'status': 'permission_denied'
                    }
            elif e.resp.status == 400:
                return {
                    'available': False,
                    'estimated_remaining': 0,
                    'status': 'bad_request'
                }
            elif e.resp.status == 401:
                return {
                    'available': False,
                    'estimated_remaining': 0,
                    'status': 'unauthorized'
                }
            else:
                return {
                    'available': False,
                    'estimated_remaining': 0,
                    'status': f'error_{e.resp.status}'
                }
        except Exception as e:
            return {
                'available': False,
                'estimated_remaining': 0,
                'status': f'connection_error'
            }
    
    def search_videos(self, keyword: str, max_results: int = 50, 
                     region_code: str = 'KR', language: str = 'ko',
                     published_after: datetime = None) -> List[Dict]:
        try:
            if published_after is None:
                published_after = datetime.now() - timedelta(days=10)
            
            search_response = self.youtube.search().list(
                q=keyword,
                part='id,snippet',
                type='video',
                maxResults=max_results,
                regionCode=region_code,
                relevanceLanguage=language,
                publishedAfter=published_after.isoformat() + 'Z',
                order='relevance'
            ).execute()
            
            video_ids = [item['id']['videoId'] for item in search_response['items']]
            return self.get_video_details(video_ids)
            
        except HttpError as e:
            raise Exception(f"YouTube API Error: {e}")
    
    def get_video_details(self, video_ids: List[str]) -> List[Dict]:
        try:
            videos_response = self.youtube.videos().list(
                part='snippet,statistics,contentDetails',
                id=','.join(video_ids)
            ).execute()
            
            results = []
            for video in videos_response['items']:
                snippet = video['snippet']
                stats = video['statistics']
                content_details = video['contentDetails']
                
                # 채널 정보 가져오기
                channel_info = self.get_channel_info(snippet['channelId'])
                
                # 시간당 조회수 계산
                upload_date = datetime.fromisoformat(snippet['publishedAt'].replace('Z', '+00:00'))
                hours_since_upload = (datetime.now().astimezone() - upload_date).total_seconds() / 3600
                hourly_views = int(stats.get('viewCount', 0)) / max(hours_since_upload, 1)
                
                # 좋아요/구독자 비율 계산
                likes = int(stats.get('likeCount', 0))
                subscribers = channel_info.get('subscriber_count', 0)
                like_subscriber_ratio = (likes / subscribers * 100) if subscribers > 0 else 0
                
                # 썸네일 URL 가져오기
                thumbnail_url = ''
                if 'thumbnails' in snippet:
                    thumbnails = snippet['thumbnails']
                    if 'medium' in thumbnails:
                        thumbnail_url = thumbnails['medium']['url']
                    elif 'default' in thumbnails:
                        thumbnail_url = thumbnails['default']['url']
                
                # 영상 길이를 초 단위로 변환
                duration_seconds = 0
                duration_str = content_details.get('duration', '')
                if duration_str:
                    try:
                        duration = isodate.parse_duration(duration_str)
                        duration_seconds = int(duration.total_seconds())
                    except:
                        duration_seconds = 0
                
                # 쇼츠 여부 확인
                video_id = video['id']
                is_short = self.check_if_short(video_id)
                
                results.append({
                    'channel_name': snippet['channelTitle'],
                    'channel_thumbnail': channel_info.get('thumbnail', ''),
                    'title': snippet['title'],
                    'upload_date': upload_date.strftime('%Y-%m-%d %H:%M'),
                    'view_count': int(stats.get('viewCount', 0)),
                    'hourly_views': round(hourly_views, 1),
                    'subscriber_count': subscribers,
                    'like_subscriber_ratio': round(like_subscriber_ratio, 2),
                    'duration': content_details.get('duration', ''),
                    'duration_seconds': duration_seconds,
                    'is_short': is_short,
                    'video_url': f"https://www.youtube.com/watch?v={video['id']}",
                    'channel_url': f"https://www.youtube.com/channel/{snippet['channelId']}",
                    'thumbnail_url': thumbnail_url
                })
            
            return results
            
        except HttpError as e:
            raise Exception(f"YouTube API Error: {e}")
    
    def get_channel_info(self, channel_id: str) -> Dict:
        try:
            channel_response = self.youtube.channels().list(
                part='snippet,statistics',
                id=channel_id
            ).execute()
            
            if channel_response['items']:
                channel = channel_response['items'][0]
                return {
                    'subscriber_count': int(channel['statistics'].get('subscriberCount', 0)),
                    'thumbnail': channel['snippet']['thumbnails']['default']['url']
                }
            return {'subscriber_count': 0, 'thumbnail': ''}
            
        except HttpError:
            return {'subscriber_count': 0, 'thumbnail': ''}
    
    def check_if_short(self, video_id: str) -> bool:
        """URL 기반으로 영상이 쇼츠인지 확인"""
        try:
            shorts_url = f"https://www.youtube.com/shorts/{video_id}"
            response = requests.head(shorts_url, timeout=5, allow_redirects=False)
            # 200 응답이면 쇼츠, 리다이렉트되면 일반 영상
            return response.status_code == 200
        except:
            return False
    
    def get_channel_info_by_id(self, channel_id: str) -> Dict:
        """채널 ID로 채널 정보 조회"""
        try:
            channel_response = self.youtube.channels().list(
                part='snippet,statistics',
                id=channel_id
            ).execute()
            
            if channel_response['items']:
                channel = channel_response['items'][0]
                snippet = channel['snippet']
                statistics = channel['statistics']
                
                return {
                    'channel_id': channel_id,
                    'channel_title': snippet['title'],
                    'description': snippet['description'][:100] + '...' if len(snippet['description']) > 100 else snippet['description'],
                    'thumbnail': snippet['thumbnails']['default']['url'] if 'thumbnails' in snippet else '',
                    'subscriber_count': statistics.get('subscriberCount', '0'),
                    'video_count': statistics.get('videoCount', '0')
                }
            else:
                raise Exception("채널을 찾을 수 없습니다")
                
        except HttpError as e:
            raise Exception(f"채널 정보 조회 실패: {e}")
    
    def get_channels_info_by_ids(self, channel_ids: List[str]) -> List[Dict]:
        """여러 채널 ID로 채널 정보 일괄 조회"""
        try:
            channels_info = []
            # API 호출 제한을 고려하여 50개씩 나누어 처리
            for i in range(0, len(channel_ids), 50):
                batch_ids = channel_ids[i:i+50]
                
                channel_response = self.youtube.channels().list(
                    part='snippet,statistics',
                    id=','.join(batch_ids)
                ).execute()
                
                for channel in channel_response['items']:
                    snippet = channel['snippet']
                    statistics = channel['statistics']
                    
                    channels_info.append({
                        'channel_id': channel['id'],
                        'channel_title': snippet['title'],
                        'description': snippet['description'][:100] + '...' if len(snippet['description']) > 100 else snippet['description'],
                        'thumbnail': snippet['thumbnails']['default']['url'] if 'thumbnails' in snippet else '',
                        'subscriber_count': statistics.get('subscriberCount', '0'),
                        'video_count': statistics.get('videoCount', '0')
                    })
            
            return channels_info
            
        except HttpError as e:
            raise Exception(f"채널 정보 조회 실패: {e}")
    
    def get_channel_id_from_url(self, channel_url: str) -> str:
        """채널 URL에서 채널 ID 추출"""
        try:
            # 다양한 채널 URL 형태 처리
            if '/channel/' in channel_url:
                # https://www.youtube.com/channel/UC_x5XG1OV2P6uZZ5FSM9Ttw
                channel_id = channel_url.split('/channel/')[-1].split('/')[0].split('?')[0]
                return channel_id
            elif '/@' in channel_url:
                # https://www.youtube.com/@channelname -> handle로 검색해서 채널 ID 찾기
                handle = channel_url.split('/@')[-1].split('/')[0].split('?')[0]
                return self.get_channel_id_by_handle(handle)
            elif '/c/' in channel_url:
                # https://www.youtube.com/c/channelname -> custom URL로 검색
                custom_url = channel_url.split('/c/')[-1].split('/')[0].split('?')[0]
                return self.get_channel_id_by_custom_url(custom_url)
            elif '/user/' in channel_url:
                # https://www.youtube.com/user/username -> 사용자명으로 검색
                username = channel_url.split('/user/')[-1].split('/')[0].split('?')[0]
                return self.get_channel_id_by_username(username)
            else:
                raise Exception("지원하지 않는 채널 URL 형식입니다.")
        except Exception as e:
            raise Exception(f"채널 URL 처리 실패: {e}")
    
    def get_channel_id_by_handle(self, handle: str) -> str:
        """채널 핸들(@이름)로 채널 ID 조회"""
        try:
            # Search API를 사용해서 채널 검색
            search_response = self.youtube.search().list(
                part='snippet',
                q=handle,
                type='channel',
                maxResults=10
            ).execute()
            
            for item in search_response['items']:
                # 핸들이 정확히 일치하는 채널 찾기
                if item['snippet']['title'].lower() == handle.lower() or handle.lower() in item['snippet']['title'].lower():
                    return item['snippet']['channelId']
            
            raise Exception(f"핸들 '{handle}'에 해당하는 채널을 찾을 수 없습니다.")
        except HttpError as e:
            raise Exception(f"채널 핸들 검색 실패: {e}")
    
    def get_channel_id_by_custom_url(self, custom_url: str) -> str:
        """커스텀 URL로 채널 ID 조회"""
        # Custom URL은 Search API로 검색
        return self.get_channel_id_by_handle(custom_url)
    
    def get_channel_id_by_username(self, username: str) -> str:
        """사용자명으로 채널 ID 조회"""
        try:
            # 사용자명으로 채널 조회
            channel_response = self.youtube.channels().list(
                part='id',
                forUsername=username
            ).execute()
            
            if channel_response['items']:
                return channel_response['items'][0]['id']
            else:
                # 사용자명이 없으면 검색으로 시도
                return self.get_channel_id_by_handle(username)
        except HttpError as e:
            raise Exception(f"사용자명 조회 실패: {e}")
    
    def get_channel_subscriptions(self, my_channel_url: str) -> List[Dict]:
        """내 채널 URL로 구독 채널 목록 조회 (공개된 구독 목록만)"""
        try:
            # 채널 URL에서 채널 ID 추출
            my_channel_id = self.get_channel_id_from_url(my_channel_url)
            
            # 해당 채널의 구독 목록 조회 (공개된 것만)
            subscriptions_response = self.youtube.subscriptions().list(
                part='snippet',
                channelId=my_channel_id,
                maxResults=50
            ).execute()
            
            subscriptions = []
            for item in subscriptions_response['items']:
                snippet = item['snippet']
                subscriptions.append({
                    'channel_id': snippet['resourceId']['channelId'],
                    'channel_title': snippet['title'],
                    'description': snippet['description'][:100] + '...' if len(snippet['description']) > 100 else snippet['description'],
                    'thumbnail': snippet['thumbnails']['default']['url'] if 'thumbnails' in snippet else '',
                    'published_at': snippet['publishedAt']
                })
            
            return subscriptions
            
        except HttpError as e:
            error_msg = str(e).lower()
            if 'forbidden' in error_msg or '403' in error_msg:
                raise Exception("구독 목록이 비공개로 설정되어 있거나 접근 권한이 없습니다.")
            else:
                raise Exception(f"구독 채널 조회 실패: {e}")
        except Exception as e:
            raise Exception(f"구독 채널 조회 실패: {e}")
    
    def search_videos_from_subscribed_channels(self, subscribed_channel_ids: List[str], max_results: int = 50, 
                                             region_code: str = 'KR', language: str = 'ko',
                                             published_after: datetime = None, **filters) -> List[Dict]:
        """구독 채널들에서 최신 인기 영상 검색 (키워드 무관)"""
        try:
            all_results = []
            
            if published_after is None:
                published_after = datetime.now() - timedelta(days=10)
            
            # 각 채널에서 인기 영상들 가져오기
            for channel_id in subscribed_channel_ids:
                try:
                    # 채널의 최신 인기 영상들 검색
                    search_response = self.youtube.search().list(
                        part='id,snippet',
                        channelId=channel_id,
                        type='video',
                        maxResults=min(max_results // len(subscribed_channel_ids) + 2, 10),
                        regionCode=region_code,
                        relevanceLanguage=language,
                        publishedAfter=published_after.isoformat() + 'Z',
                        order='viewCount'  # 조회수 순으로 정렬
                    ).execute()
                    
                    if search_response['items']:
                        video_ids = [item['id']['videoId'] for item in search_response['items']]
                        channel_results = self.get_video_details(video_ids)
                        all_results.extend(channel_results)
                        
                except HttpError:
                    # 개별 채널 검색 실패시 건너뛰기
                    continue
            
            # 결과 수 제한 및 인기도 순 정렬
            all_results.sort(key=lambda x: x.get('hourly_views', 0), reverse=True)
            return all_results[:max_results]
            
        except Exception as e:
            raise Exception(f"구독 채널 검색 실패: {e}")
    
    def search_videos_by_channels(self, keyword: str, channel_ids: List[str], max_results: int = 50, 
                                 region_code: str = 'KR', language: str = 'ko',
                                 published_after: datetime = None) -> List[Dict]:
        """특정 채널들에서 키워드 검색"""
        try:
            all_results = []
            
            for channel_id in channel_ids:
                try:
                    if published_after is None:
                        published_after = datetime.now() - timedelta(days=10)
                    
                    search_response = self.youtube.search().list(
                        q=keyword,
                        part='id,snippet',
                        type='video',
                        channelId=channel_id,
                        maxResults=min(max_results // len(channel_ids) + 5, 20),  # 채널당 최대 결과 수
                        regionCode=region_code,
                        relevanceLanguage=language,
                        publishedAfter=published_after.isoformat() + 'Z',
                        order='relevance'
                    ).execute()
                    
                    if search_response['items']:
                        video_ids = [item['id']['videoId'] for item in search_response['items']]
                        channel_results = self.get_video_details(video_ids)
                        all_results.extend(channel_results)
                        
                except HttpError:
                    # 개별 채널 검색 실패시 건너뛰기
                    continue
            
            # 결과 수 제한
            return all_results[:max_results]
            
        except Exception as e:
            raise Exception(f"채널별 검색 실패: {e}")

class APIKeyDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('API 키 설정')
        self.setGeometry(200, 200, 600, 700)

        layout = QVBoxLayout(self)

        # 제목
        title_label = QLabel("YouTube Hot Finder API 키 설정")
        title_label.setStyleSheet("QLabel { font-weight: bold; font-size: 16px; margin-bottom: 10px; }")
        layout.addWidget(title_label)

        # YouTube Data API 설정
        youtube_group = QGroupBox("1. YouTube Data API v3")
        youtube_layout = QVBoxLayout(youtube_group)

        youtube_help = QTextBrowser()
        youtube_help.setMaximumHeight(100)
        youtube_help.setOpenExternalLinks(True)  # 외부 링크 열기 활성화
        youtube_help.setHtml("""
        <p><b>YouTube Data API v3 키 발급 방법:</b></p>
        <ol>
        <li><a href="https://console.cloud.google.com/">Google Cloud Console</a>에 접속</li>
        <li>프로젝트 생성 → API 및 서비스 → 라이브러리</li>
        <li>"YouTube Data API v3" 검색 후 사용 설정</li>
        <li>사용자 인증 정보 → API 키 만들기</li>
        </ol>
        """)
        youtube_layout.addWidget(youtube_help)

        self.youtube_api_input = QLineEdit()
        self.youtube_api_input.setPlaceholderText("YouTube Data API v3 키를 입력하세요")
        self.youtube_api_input.setText(APIKeyManager.load_api_key())
        youtube_layout.addWidget(self.youtube_api_input)

        layout.addWidget(youtube_group)

        # Google Translate API 설정
        translate_group = QGroupBox("2. Google Translate API")
        translate_layout = QVBoxLayout(translate_group)

        translate_help = QTextBrowser()
        translate_help.setMaximumHeight(100)
        translate_help.setOpenExternalLinks(True)  # 외부 링크 열기 활성화
        translate_help.setHtml("""
        <p><b>Google Translate API 키 발급 방법:</b></p>
        <ol>
        <li><a href="https://console.cloud.google.com/">Google Cloud Console</a>에서 같은 프로젝트 사용</li>
        <li>API 및 서비스 → 라이브러리</li>
        <li>"Cloud Translation API" 검색 후 사용 설정</li>
        <li>같은 API 키 사용 가능 (또는 별도 키 생성)</li>
        </ol>
        """)
        translate_layout.addWidget(translate_help)

        self.translate_api_input = QLineEdit()
        self.translate_api_input.setPlaceholderText("Google Translate API 키를 입력하세요")
        self.translate_api_input.setText(APIKeyManager.load_translate_api_key())
        translate_layout.addWidget(self.translate_api_input)

        layout.addWidget(translate_group)

        # Google Gemini API 설정
        gemini_group = QGroupBox("3. Google Gemini API")
        gemini_layout = QVBoxLayout(gemini_group)

        gemini_help = QTextBrowser()
        gemini_help.setMaximumHeight(100)
        gemini_help.setOpenExternalLinks(True)  # 외부 링크 열기 활성화
        gemini_help.setHtml("""
        <p><b>Google Gemini API 키 발급 방법:</b></p>
        <ol>
        <li><a href="https://ai.google.dev/">Google AI Studio</a>에 접속</li>
        <li>"Get API key" 버튼 클릭</li>
        <li>Google 계정으로 로그인</li>
        <li>"Create API key" 버튼으로 키 생성</li>
        </ol>
        """)
        gemini_layout.addWidget(gemini_help)

        self.gemini_api_input = QLineEdit()
        self.gemini_api_input.setPlaceholderText("Google Gemini API 키를 입력하세요")
        self.gemini_api_input.setText(APIKeyManager.load_gemini_api_key())
        gemini_layout.addWidget(self.gemini_api_input)

        layout.addWidget(gemini_group)

        # 주의사항
        warning_group = QGroupBox("⚠️ 주의사항")
        warning_layout = QVBoxLayout(warning_group)

        warning_text = QLabel("""
• API 키는 암호화되어 로컬에 안전하게 저장됩니다.
• YouTube API는 일일 할당량이 10,000 units입니다.
• Google Translate API는 유료 서비스입니다 (월 $20까지 무료).
• Gemini API는 월 1,500회까지 무료입니다.
• API 키는 절대 다른 사람과 공유하지 마세요!
        """)
        warning_text.setWordWrap(True)
        warning_text.setStyleSheet("QLabel { color: #d32f2f; }")
        warning_layout.addWidget(warning_text)

        layout.addWidget(warning_group)

        # 버튼
        button_layout = QHBoxLayout()

        save_button = QPushButton("저장")
        save_button.clicked.connect(self.save_api_keys)
        button_layout.addWidget(save_button)

        cancel_button = QPushButton("취소")
        cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(cancel_button)

        layout.addLayout(button_layout)

    def save_api_keys(self):
        """API 키들 저장"""
        youtube_key = self.youtube_api_input.text().strip()
        translate_key = self.translate_api_input.text().strip()
        gemini_key = self.gemini_api_input.text().strip()

        if not youtube_key:
            QMessageBox.warning(self, "경고", "YouTube API 키는 필수입니다.")
            return

        try:
            # YouTube API 키 저장
            if not APIKeyManager.save_api_key(youtube_key):
                raise Exception("YouTube API 키 저장 실패")

            # Google Translate API 키 저장 (선택사항)
            if translate_key:
                if not APIKeyManager.save_translate_api_key(translate_key):
                    raise Exception("Google Translate API 키 저장 실패")

            # Gemini API 키 저장 (선택사항)
            if gemini_key:
                if not APIKeyManager.save_gemini_api_key(gemini_key):
                    raise Exception("Gemini API 키 저장 실패")

            QMessageBox.information(self, "완료", "API 키가 성공적으로 저장되었습니다.")
            self.accept()

        except Exception as e:
            QMessageBox.critical(self, "오류", f"API 키 저장 중 오류가 발생했습니다:\n{str(e)}")

class ScriptInstructionsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('스크립트 지침설정')
        self.setGeometry(200, 200, 600, 500)

        layout = QVBoxLayout(self)

        # 제목
        title_label = QLabel("스크립트 지침설정")
        title_label.setStyleSheet("QLabel { font-weight: bold; font-size: 16px; margin-bottom: 10px; }")
        layout.addWidget(title_label)

        # 쇼츠 지침 그룹
        shorts_group = QGroupBox("쇼츠 지침")
        shorts_layout = QVBoxLayout(shorts_group)

        self.shorts_text = QTextEdit()
        self.shorts_text.setPlaceholderText("쇼츠 콘텐츠에 대한 지침을 입력하세요...")
        self.shorts_text.setMaximumHeight(150)
        shorts_layout.addWidget(self.shorts_text)
        layout.addWidget(shorts_group)

        # 롱폼 지침 그룹
        longform_group = QGroupBox("롱폼 지침")
        longform_layout = QVBoxLayout(longform_group)

        self.longform_text = QTextEdit()
        self.longform_text.setPlaceholderText("롱폼 콘텐츠에 대한 지침을 입력하세요...")
        self.longform_text.setMaximumHeight(150)
        longform_layout.addWidget(self.longform_text)
        layout.addWidget(longform_group)

        # 버튼 레이아웃
        button_layout = QHBoxLayout()

        self.save_btn = QPushButton("저장")
        self.save_btn.clicked.connect(self.save_instructions)
        button_layout.addWidget(self.save_btn)

        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_btn)

        layout.addLayout(button_layout)

        # 기존 지침 불러오기
        self.load_existing_instructions()

    def load_existing_instructions(self):
        """기존에 저장된 지침 불러오기"""
        try:
            import json
            import os

            config_file = "script_instructions.json"
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.shorts_text.setPlainText(data.get('shorts', ''))
                    self.longform_text.setPlainText(data.get('longform', ''))
            else:
                # 기본 지침 설정
                self.set_default_instructions()
        except Exception as e:
            self.set_default_instructions()  # 오류 시에도 기본 지침 설정

    def set_default_instructions(self):
        """기본 지침 설정"""
        default_shorts = """📌 유튜브 쇼츠 대본 제작 지침서
1. 글 입력 → 핵심 추출
원문을 읽고 핵심 사건·감정·메시지를 1~2줄로 요약
독자가 가장 놀랄만한 반전 포인트를 찾아 후킹으로 활용
키워드(SEO용)를 3~5개 뽑아 제목/자막/해시태그에 반영

2. 6단계 스크립트 구조
1️⃣ 인트로 후킹 (0~3초)
강렬한 질문, 충격적인 사실, 숫자, 비교 사용
예: "상상해 보셨나요? 100억을 숨긴 엄마의 진짜 이유!"
2️⃣ 도입 궁금증 (3~8초)
왜 이런 일이 벌어졌는지 의문을 제기
예: "아들 셋 앞에서 왜 거지 행세를 했을까요?"
3️⃣ 핵심 상황 요약 (8~25초)
원문 내용을 짧고 명확하게 설명 (중복·군더더기 제거)
사건 전개를 긴장감 있게 전달
4️⃣ 감정/드라마 강조 (25~40초)
등장인물의 감정(분노, 눈물, 충격)을 짧은 대사로 삽입
시청자의 공감 유도 ("여러분이라면 어떻게 했을까요?")
5️⃣ 반전/결말 (40~55초)
원문 마지막 메시지나 교훈을 강렬한 클라이맥스로 전달
예: "결국 엄마의 복수는… 상상도 못 한 방식이었습니다."
6️⃣ 콜투액션 (55~60초)
짧고 자연스럽게 CTA 삽입
예: "믿기지 않으시죠? 더 놀라운 이야기는 계속 이어집니다. 좋아요와 구독!"

3. SEO & 유지 전략
SEO 최적화: 제목·인트로에 핵심 키워드(사건/인물/숫자) 삽입
이탈 방지: "과연…" "그런데 문제는…" 같은 미완성 문장 사용
자막 전략: 중요한 단어는 1~2개 키워드만 굵게, 짧고 빠른 텍스트 컷
스토리텔링: 시청자가 "끝까지 들어야" 궁금증이 풀리도록 구성

4. 최종 체크리스트
60초 이내인가?
인트로 3초 안에 시선을 잡았는가?
반전/클라이맥스가 있는가?
SEO 키워드가 제목과 대본에 반영되었는가?
시청자가 끝까지 볼 이유가 있는가?"""

        default_longform = """🎬 유튜브 롱폼 대본 제작 지침서
1. 글 입력 → 분석 & 구조 설계
원문을 3~5개의 핵심 메시지로 나눔
각 메시지를 **스토리 블록(에피소드 단위)**으로 재배치
SEO 키워드를 제목 / 챕터 타임라인 / 썸네일에 반영

2. 7단계 스크립트 구조 (10~15분 기준)
1️⃣ 인트로 후킹 (0~30초)
강렬한 질문/충격적 팩트 제시
영상 전체를 관통하는 주제 + 궁금증 선포
예: "왜 어떤 사람들은 평생 돈을 벌고도 가난하게 살까요?"
2️⃣ 프롤로그 (30초~2분)
배경 설명, 맥락 정리
짧은 개인 경험·사례로 공감대 형성
3️⃣ 본론 파트 1 (2~5분)
핵심 메시지 첫 번째 제시
구체적 사례, 데이터, 비교자료 활용
소주제 끝마다 미묘한 질문 던져 다음 파트로 연결
4️⃣ 본론 파트 2 (5~8분)
두 번째 핵심 메시지
긴장감 있는 사례(성공/실패 대비)로 시청 집중 유지
"그런데 더 충격적인 건…" 같은 전환 문구 사용
5️⃣ 본론 파트 3 (8~11분)
세 번째 핵심 메시지 또는 클라이맥스
드라마틱한 전개(반전, 결론의 힌트) 삽입
시청자가 끝까지 보고 싶게 만드는 갈등 구조 유지
6️⃣ 결론 & 교훈 (11~13분)
요약 정리
원문 주제를 시청자의 삶에 연결
"결국 이 이야기가 우리에게 던지는 메시지는…"
7️⃣ 콜투액션 (13~15분)
"더 많은 이야기를 원하신다면…"
자연스러운 CTA (구독, 좋아요, 다음 영상 예고)

3. SEO & 시청 유지 전략
SEO 최적화:
제목: 키워드 + 감정 자극 문구 (예: "시니어도 유튜브로 연금 만드는 법")
설명란: 키워드 중심 문장 + 타임라인
태그: 주제 관련 키워드 다양하게 삽입
이탈 방지:
파트 끝마다 "그런데 진짜 문제는…" 같은 미완성 문장
3~4분마다 새로운 긴장감 요소 배치
스토리텔링 강화:
인물 사례, 감정 묘사, 질문 던지기
영상 길이 대비 3~5회 감정 기복 넣기

4. 제작 시 체크리스트
첫 30초 후킹으로 클릭 유지 성공했는가?
3분 단위로 흐름 전환이 있는가?
사례, 데이터, 감정 요소가 균형 있게 들어갔는가?
결론이 명확히 삶과 연결되었는가?
CTA가 자연스럽고 다음 영상으로 이어지는가?"""

        self.shorts_text.setPlainText(default_shorts)
        self.longform_text.setPlainText(default_longform)

    def save_instructions(self):
        """지침 저장하기"""
        try:
            import json

            data = {
                'shorts': self.shorts_text.toPlainText(),
                'longform': self.longform_text.toPlainText()
            }

            config_file = "script_instructions.json"
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            QMessageBox.information(self, "저장 완료", "스크립트 지침이 성공적으로 저장되었습니다.")
            self.accept()

        except Exception as e:
            QMessageBox.critical(self, "오류", f"지침 저장 중 오류가 발생했습니다:\n{str(e)}")

class ScriptEditorDialog(QDialog):
    def __init__(self, video_url: str, video_title: str = "", video_type: str = "롱폼", parent=None):
        super().__init__(parent)
        self.video_url = video_url
        self.video_title = video_title
        self.video_type = video_type
        self.video_id = self.extract_video_id(video_url)
        self.init_ui()

        # 로딩 오버레이 초기화
        self.loading_overlay = LoadingOverlay(self)
        self.loading_overlay.hide()

    def extract_video_id(self, video_url: str) -> str:
        """YouTube URL에서 비디오 ID 추출"""
        try:
            if 'watch?v=' in video_url:
                return video_url.split('watch?v=')[1].split('&')[0]
            elif 'youtu.be/' in video_url:
                return video_url.split('youtu.be/')[1].split('?')[0]
            else:
                return ""
        except:
            return ""

    def load_script_instructions(self):
        """저장된 스크립트 지침 불러오기"""
        try:
            import json
            import os

            config_file = "script_instructions.json"
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get('shorts', ''), data.get('longform', '')
            return "", ""
        except Exception as e:
            return "", ""

    def init_ui(self):
        self.setWindowTitle(f'스크립트 편집 - {self.video_title[:50]}...')
        self.setGeometry(100, 100, 1400, 800)

        layout = QVBoxLayout(self)

        # 제목 영역
        title_layout = QHBoxLayout()
        title_label = QLabel(f"📝 스크립트 편집: {self.video_title}")
        title_label.setStyleSheet("QLabel { font-weight: bold; font-size: 14px; }")
        title_layout.addWidget(title_label)

        video_link_btn = QPushButton("🎬 원본 영상 보기")
        video_link_btn.clicked.connect(self.open_original_video)
        title_layout.addWidget(video_link_btn)

        layout.addLayout(title_layout)

        # 3분할 스플리터
        splitter = QSplitter(Qt.Horizontal)

        # 왼쪽: 원본 스크립트
        left_group = QGroupBox("원본 스크립트")
        left_layout = QVBoxLayout(left_group)

        # 스크립트 로드 버튼
        load_btn_layout = QHBoxLayout()
        self.load_script_btn = QPushButton("📥 스크립트 로드")
        self.load_script_btn.clicked.connect(self.load_script)
        load_btn_layout.addWidget(self.load_script_btn)

        self.script_status_label = QLabel("스크립트를 로드해주세요")
        self.script_status_label.setStyleSheet("QLabel { color: #666; font-size: 11px; }")
        load_btn_layout.addWidget(self.script_status_label)
        load_btn_layout.addStretch()

        left_layout.addLayout(load_btn_layout)

        # 원본 스크립트 텍스트
        self.original_script = QPlainTextEdit()
        self.original_script.setPlaceholderText("여기에 원본 스크립트가 표시됩니다...\n\n💡 팁: 자막이 없는 영상의 경우 직접 스크립트를 복사해서 붙여넣을 수 있습니다.")
        self.original_script.setReadOnly(False)  # 편집 가능하게 변경
        left_layout.addWidget(self.original_script)

        splitter.addWidget(left_group)

        # 가운데: 번역된 스크립트
        middle_group = QGroupBox("번역된 스크립트")
        middle_layout = QVBoxLayout(middle_group)

        # 번역 버튼
        translate_btn_layout = QHBoxLayout()
        self.translate_btn = QPushButton("🌍 한국어로 번역")
        self.translate_btn.clicked.connect(self.translate_script)
        self.translate_btn.setEnabled(False)
        translate_btn_layout.addWidget(self.translate_btn)

        self.translate_status_label = QLabel("번역 대기 중")
        self.translate_status_label.setStyleSheet("QLabel { color: #666; font-size: 11px; }")
        translate_btn_layout.addWidget(self.translate_status_label)
        translate_btn_layout.addStretch()

        middle_layout.addLayout(translate_btn_layout)

        # 번역된 스크립트 텍스트
        self.translated_script = QPlainTextEdit()
        self.translated_script.setPlaceholderText("번역된 스크립트가 여기에 표시됩니다...")
        middle_layout.addWidget(self.translated_script)

        splitter.addWidget(middle_group)

        # 오른쪽: 유튜브 대본 만들기
        right_group = QGroupBox("유튜브 대본 만들기")
        right_layout = QVBoxLayout(right_group)

        # 대본 생성 버튼들
        buttons_layout = QHBoxLayout()

        # 쇼츠 대본 생성 버튼
        self.shorts_btn = QPushButton("🎬 쇼츠대본 생성")
        self.shorts_btn.clicked.connect(self.generate_shorts_script)
        self.shorts_btn.setEnabled(False)
        if hasattr(self, 'longform_btn'):
            self.longform_btn.setEnabled(False)
        buttons_layout.addWidget(self.shorts_btn)

        # 롱폼 대본 생성 버튼
        self.longform_btn = QPushButton("🎬 롱폼대본 생성")
        self.longform_btn.clicked.connect(self.generate_longform_script)
        if hasattr(self, 'longform_btn'):
            self.longform_btn.setEnabled(False)
        buttons_layout.addWidget(self.longform_btn)

        buttons_layout.addStretch()
        right_layout.addLayout(buttons_layout)

        # 복사하기 버튼 레이아웃 (초기에는 숨김)
        copy_layout = QHBoxLayout()
        self.copy_shorts_btn = QPushButton("📋 쇼츠 대본 복사")
        self.copy_shorts_btn.clicked.connect(self.copy_shorts_script)
        self.copy_shorts_btn.setVisible(False)
        copy_layout.addWidget(self.copy_shorts_btn)

        self.copy_longform_btn = QPushButton("📋 롱폼 대본 복사")
        self.copy_longform_btn.clicked.connect(self.copy_longform_script)
        self.copy_longform_btn.setVisible(False)
        copy_layout.addWidget(self.copy_longform_btn)

        copy_layout.addStretch()
        right_layout.addLayout(copy_layout)

        # 상태 표시 레이블
        self.script_status_label = QLabel("번역된 스크립트가 있어야 대본을 생성할 수 있습니다")
        self.script_status_label.setStyleSheet("QLabel { color: #666; font-size: 11px; }")
        right_layout.addWidget(self.script_status_label)

        # 대본 출력 영역
        output_layout = QVBoxLayout()

        # 쇼츠 대본 출력 영역
        shorts_label = QLabel("쇼츠 대본:")
        shorts_label.setStyleSheet("QLabel { font-weight: bold; margin-top: 10px; }")
        output_layout.addWidget(shorts_label)

        self.shorts_script = QPlainTextEdit()
        self.shorts_script.setPlaceholderText("생성된 쇼츠 대본이 여기에 표시됩니다...")
        self.shorts_script.setMaximumHeight(200)
        output_layout.addWidget(self.shorts_script)

        # 롱폼 대본 출력 영역
        longform_label = QLabel("롱폼 대본:")
        longform_label.setStyleSheet("QLabel { font-weight: bold; margin-top: 10px; }")
        output_layout.addWidget(longform_label)

        self.longform_script = QPlainTextEdit()
        self.longform_script.setPlaceholderText("생성된 롱폼 대본이 여기에 표시됩니다...")
        self.longform_script.setMaximumHeight(200)
        output_layout.addWidget(self.longform_script)

        right_layout.addLayout(output_layout)

        right_layout.addStretch()
        splitter.addWidget(right_group)

        # 스플리터 비율 설정 (4:4:2)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 2)

        layout.addWidget(splitter)

        # 하단 버튼
        button_layout = QHBoxLayout()

        export_btn = QPushButton("💾 내보내기")
        export_btn.clicked.connect(self.export_script)
        button_layout.addWidget(export_btn)

        button_layout.addStretch()

        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)

        layout.addLayout(button_layout)

    def open_original_video(self):
        """원본 영상 열기"""
        QDesktopServices.openUrl(QUrl(self.video_url))

    def load_script(self):
        """YouTube Transcript API로 스크립트 로드 (OAuth 불필요)"""
        if not self.video_id:
            QMessageBox.warning(self, "오류", "올바른 YouTube URL이 아닙니다.\n\n지원하는 URL 형식:\n• https://www.youtube.com/watch?v=VIDEO_ID\n• https://youtu.be/VIDEO_ID")
            return

        # 자막 로드 중 표시 (애니메이션 없음)
        self.script_status_label.setText("자막 검색 중...")

        self.load_script_btn.setEnabled(False)
        self.script_status_label.setText("자막 검색 중...")
        self.script_status_label.setStyleSheet("QLabel { color: #666; font-size: 11px; }")

        try:
            # YouTube Transcript API로 자막 가져오기 (OAuth 불필요)
            script_text = self.fetch_video_captions("", self.video_id)  # API 키 불필요

            if script_text and not script_text.startswith("❌") and not script_text.startswith("⚠️"):
                self.original_script.setPlainText(script_text)
                self.script_status_label.setText("✅ 자막 로드 완료")
                self.script_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")
                self.translate_btn.setEnabled(True)

                # 성공 메시지
                if "한국어" in script_text:
                    QMessageBox.information(self, "성공", "한국어 자막을 성공적으로 가져왔습니다! 🎉")
                elif "영어" in script_text:
                    QMessageBox.information(self, "성공", "영어 자막을 가져왔습니다.\n번역 버튼을 눌러 한국어로 번역할 수 있습니다.")
                else:
                    QMessageBox.information(self, "성공", "자막을 가져왔습니다.\n번역 기능을 사용해 한국어로 번역할 수 있습니다.")
            else:
                # 오류 상황 처리
                self.original_script.setPlainText(script_text if script_text else "자막을 찾을 수 없습니다.")
                self.script_status_label.setText("❌ 자막 없음")
                self.script_status_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")

                if "자막이 비활성화" in script_text:
                    QMessageBox.information(self, "자막 없음",
                        "이 영상은 자막을 제공하지 않습니다.\n\n"
                        "💡 해결 방법:\n"
                        "• 다른 영상을 선택해보세요\n"
                        "• 직접 스크립트를 복사해서 붙여넣을 수 있습니다\n"
                        "• 자막이 있는 영상을 찾아보세요")
                elif "영상을 찾을 수 없습니다" in script_text:
                    QMessageBox.warning(self, "영상 오류",
                        "영상에 접근할 수 없습니다.\n\n"
                        "• 영상이 삭제되었거나 비공개일 수 있습니다\n"
                        "• URL이 올바른지 확인해주세요")
                else:
                    QMessageBox.information(self, "자막 없음",
                        "이 영상에는 자막이 없습니다.\n\n"
                        "원본 스크립트 영역에 직접 텍스트를 붙여넣어서 사용할 수 있습니다.")

        except Exception as e:
            self.script_status_label.setText("❌ 로드 실패")
            self.script_status_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
            QMessageBox.critical(self, "오류", f"자막 로드 중 오류가 발생했습니다:\n\n{str(e)}\n\n다시 시도해보세요.")

        finally:
            self.load_script_btn.setEnabled(True)

    def fetch_video_captions(self, api_key: str, video_id: str) -> str:
        """YouTube Transcript API로 비디오 자막 가져오기 (OAuth 불필요)"""
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            from youtube_transcript_api._errors import TranscriptsDisabled, NoTranscriptFound

            # YouTube Transcript API 인스턴스 생성
            yt_api = YouTubeTranscriptApi()

            # 한국어 자막을 우선적으로 시도
            try:
                transcript_list = yt_api.list(video_id)

                # 한국어 자막 찾기
                try:
                    transcript = transcript_list.find_transcript(['ko', 'ko-KR'])
                    captions = transcript.fetch()
                    language = "한국어"
                except NoTranscriptFound:
                    # 한국어가 없으면 영어 시도
                    try:
                        transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB'])
                        captions = transcript.fetch()
                        language = "영어"
                    except NoTranscriptFound:
                        # 사용 가능한 첫 번째 언어 사용
                        available_transcripts = list(transcript_list)
                        if available_transcripts:
                            transcript = available_transcripts[0]
                            captions = transcript.fetch()
                            language = transcript.language
                        else:
                            return ""

                # 자막 텍스트 조합 (시간 표시 제거)
                full_text = []
                for caption in captions:
                    text = caption.text.strip()
                    if text:  # 빈 텍스트는 제외
                        full_text.append(text)

                if full_text:
                    result = f"=== {language} 자막 ===\n"
                    result += f"비디오 ID: {video_id}\n"
                    result += f"총 {len(full_text)}개 자막 세그먼트\n\n"
                    # 텍스트를 줄바꿈으로 연결하여 읽기 쉽게 만듦
                    result += "\n".join(full_text)
                    return result
                else:
                    return ""

            except TranscriptsDisabled:
                return f"비디오 ID: {video_id}\n\n❌ 이 영상은 자막이 비활성화되어 있습니다.\n\n영상 제작자가 자막을 제공하지 않거나 자막 기능을 끈 상태입니다."

        except ImportError:
            return f"비디오 ID: {video_id}\n\n⚠️ youtube-transcript-api 라이브러리가 필요합니다.\n\n설치 명령: pip install youtube-transcript-api"
        except Exception as e:
            error_message = str(e).lower()
            if "video unavailable" in error_message or "video not found" in error_message:
                return f"비디오 ID: {video_id}\n\n❌ 영상을 찾을 수 없습니다.\n\n• 영상이 삭제되었거나 비공개일 수 있습니다.\n• 영상 URL이 올바른지 확인해주세요."
            elif "transcript" in error_message and "disabled" in error_message:
                return f"비디오 ID: {video_id}\n\n❌ 자막이 비활성화되어 있습니다.\n\n이 영상에는 자막이 제공되지 않습니다."
            else:
                return f"비디오 ID: {video_id}\n\n❌ 자막 가져오기 실패\n\n오류 내용: {str(e)}\n\n다시 시도하거나 다른 영상을 선택해주세요."

    def translate_script(self):
        """Google Translate API로 스크립트 번역"""
        original_text = self.original_script.toPlainText().strip()
        if not original_text:
            QMessageBox.warning(self, "경고", "번역할 스크립트가 없습니다.")
            return

        translate_api_key = APIKeyManager.load_translate_api_key()
        if not translate_api_key:
            QMessageBox.warning(self, "오류", "Google Translate API 키를 먼저 설정해주세요.")
            return

        self.translate_btn.setEnabled(False)
        self.translate_status_label.setText("번역 중...")

        try:
            # Google Translate API로 번역
            translated_text = self.translate_text(translate_api_key, original_text)

            self.translated_script.setPlainText(translated_text)
            self.translate_status_label.setText("✅ 번역 완료")
            self.translate_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")

            # 번역 완료 시 쇼츠 대본 생성 버튼 활성화
            self.shorts_btn.setEnabled(True)
            if hasattr(self, 'longform_btn'):
                self.longform_btn.setEnabled(True)
            self.script_status_label.setText("쇼츠 대본 생성 준비 완료")

        except Exception as e:
            self.translate_status_label.setText("❌ 번역 실패")
            self.translate_status_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
            QMessageBox.critical(self, "오류", f"번역 중 오류가 발생했습니다:\n{str(e)}")

        finally:
            self.translate_btn.setEnabled(True)

    def translate_text(self, api_key: str, text: str) -> str:
        """Google Translate API로 텍스트 번역"""
        try:
            import requests

            # API 키가 비어있는지 확인
            if not api_key or api_key.strip() == "":
                return f"[번역 기능 테스트]\n\n원본 텍스트:\n{text[:200]}...\n\n※ 실제 Google Translate API 연동을 위해서는 유효한 API 키와 결제 설정이 필요합니다."

            url = "https://translation.googleapis.com/language/translate/v2"

            # Google Translate API v2 REST 요청 형식
            params = {
                'key': api_key,
                'q': text,
                'target': 'ko',
                'source': 'en',  # 영어에서 한국어로 명시적 설정
                'format': 'text'
            }

            # Content-Type 헤더 추가
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded'
            }

            response = requests.post(url, data=params, headers=headers)

            # HTTP 오류 상세 정보 제공
            if response.status_code != 200:
                error_details = ""
                try:
                    error_data = response.json()
                    if 'error' in error_data:
                        error_details = f"\nAPI 오류: {error_data['error'].get('message', '알 수 없는 오류')}"
                        error_code = error_data['error'].get('code', '')
                        if error_code:
                            error_details += f"\n오류 코드: {error_code}"
                except:
                    error_details = f"\nHTTP 오류 코드: {response.status_code}"

                raise Exception(f"Google Translate API 요청 실패{error_details}")

            result = response.json()

            if 'data' in result and 'translations' in result['data']:
                translated_text = result['data']['translations'][0]['translatedText']
                # 번역된 텍스트의 줄바꿈 처리
                translated_text = translated_text.replace('. ', '.\n').replace('? ', '?\n').replace('! ', '!\n')
                return translated_text
            else:
                raise Exception(f"번역 응답 형식 오류: {result}")

        except requests.exceptions.RequestException as e:
            raise Exception(f"네트워크 오류: {str(e)}")
        except Exception as e:
            # 실제 오류 메시지를 포함하여 재발생
            raise Exception(f"번역 중 오류 발생: {str(e)}")

    def generate_shorts_script(self):
        """Gemini API로 쇼츠 대본 생성"""
        translated_text = self.translated_script.toPlainText().strip()
        if not translated_text:
            QMessageBox.warning(self, "경고", "번역된 스크립트가 없습니다.")
            return

        gemini_api_key = APIKeyManager.load_gemini_api_key()
        if not gemini_api_key:
            QMessageBox.warning(self, "오류", "Gemini API 키를 먼저 설정해주세요.")
            return

        # 쇼츠 대본 생성 중 표시 (애니메이션 없음)
        self.script_status_label.setText("쇼츠 대본 생성 중...")

        self.shorts_btn.setEnabled(False)
        if hasattr(self, 'longform_btn'):
            self.longform_btn.setEnabled(False)
        self.script_status_label.setText("쇼츠 대본 생성 중...")

        try:
            # Gemini API로 쇼츠 대본 생성
            shorts_script = self.generate_shorts_with_gemini(gemini_api_key, translated_text)

            self.shorts_script.setPlainText(shorts_script)
            self.script_status_label.setText("✅ 쇼츠 대본 생성 완료")
            self.script_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")

            # 복사하기 버튼 표시
            self.copy_shorts_btn.setVisible(True)

        except Exception as e:
            self.script_status_label.setText("❌ 쇼츠 대본 생성 실패")
            self.script_status_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
            QMessageBox.critical(self, "오류", f"쇼츠 대본 생성 중 오류가 발생했습니다:\n{str(e)}")

        finally:
            self.shorts_btn.setEnabled(True)
            if hasattr(self, 'longform_btn'):
                self.longform_btn.setEnabled(True)

    def generate_shorts_with_gemini(self, api_key: str, content: str) -> str:
        """Gemini API로 쇼츠 대본 생성"""
        try:
            import requests

            # API 키가 비어있는지 확인
            if not api_key or api_key.strip() == "":
                return f"[쇼츠 대본 기능 테스트]\n\n원본 내용:\n{content[:200]}...\n\n※ 실제 Gemini API 연동을 위해서는 유효한 API 키가 필요합니다.\nGoogle AI Studio에서 무료 API 키를 발급받으세요."

            # 저장된 쇼츠 지침 불러오기
            shorts_instructions, longform_instructions = self.load_script_instructions()

            # 간단하고 직접적인 쇼츠 대본 생성 프롬프트
            base_prompt = f"""
번역된 결과를 쇼츠용 대본으로 만들어줘. 효과음 이런거 빼고 대사만 만들어줘.

다음 내용:
{content}

요구사항:
- 60초 이내 쇼츠 영상용 대본
- 효과음, 자막 설명 등 제외하고 순수 대사만
- 흥미롭고 매력적인 내용으로 구성
- 시청자의 관심을 끌 수 있도록 작성
"""

            if shorts_instructions.strip():
                prompt = f"{base_prompt}\n추가 지침:\n{shorts_instructions}"
            else:
                prompt = base_prompt

            # 무료 모델들을 순서대로 시도
            models_to_try = [
                "gemini-1.5-flash",  # 무료 모델
                "gemini-1.5-flash-latest",  # 최신 무료 모델
                "gemini-1.5-flash-8b"  # 더 빠른 무료 모델
            ]

            last_error = None

            for model in models_to_try:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

                    headers = {
                        'Content-Type': 'application/json',
                    }

                    data = {
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": prompt
                                    }
                                ]
                            }
                        ],
                        "generationConfig": {
                            "temperature": 0.7,
                            "maxOutputTokens": 1000,
                            "topP": 0.8,
                            "topK": 40
                        }
                    }

                    params = {'key': api_key}

                    response = requests.post(url, headers=headers, json=data, params=params)

                    if response.status_code == 200:
                        result = response.json()

                        if 'candidates' in result and len(result['candidates']) > 0:
                            candidate = result['candidates'][0]
                            if 'content' in candidate and 'parts' in candidate['content'] and len(candidate['content']['parts']) > 0:
                                generated_text = candidate['content']['parts'][0]['text']
                                # 대본 텍스트의 줄바꿈 처리
                                generated_text = generated_text.replace('. ', '.\n').replace('? ', '?\n').replace('! ', '!\n')
                                return generated_text
                    else:
                        # 이 모델에서 실패했으면 다음 모델 시도
                        try:
                            error_data = response.json()
                            if 'error' in error_data:
                                last_error = f"모델 {model}: {error_data['error'].get('message', '알 수 없는 오류')}"
                        except:
                            last_error = f"모델 {model}: HTTP {response.status_code}"
                        continue

                except Exception as e:
                    last_error = f"모델 {model}: {str(e)}"
                    continue

            # 모든 모델 시도 실패
            raise Exception(f"모든 Gemini 모델에서 실패했습니다.\n마지막 오류: {last_error}")

        except requests.exceptions.RequestException as e:
            raise Exception(f"네트워크 오류: {str(e)}")
        except Exception as e:
            if "Gemini" in str(e) or "모델" in str(e):
                raise e
            else:
                raise Exception(f"쇼츠 대본 생성 중 오류 발생: {str(e)}")

    def copy_shorts_script(self):
        """쇼츠 대본 클립보드에 복사"""
        shorts_text = self.shorts_script.toPlainText().strip()
        if not shorts_text:
            QMessageBox.warning(self, "경고", "복사할 쇼츠 대본이 없습니다.")
            return

        try:
            from PySide6.QtGui import QClipboard
            clipboard = QApplication.clipboard()
            clipboard.setText(shorts_text)

            # 성공 메시지 표시
            self.script_status_label.setText("✅ 클립보드에 복사되었습니다")
            self.script_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")

            # 3초 후 원래 상태로 복원
            QTimer.singleShot(3000, lambda: self.script_status_label.setText("✅ 쇼츠 대본 생성 완료"))

        except Exception as e:
            QMessageBox.critical(self, "오류", f"클립보드 복사 중 오류가 발생했습니다:\n{str(e)}")

    def generate_longform_script(self):
        """Gemini API로 롱폼 대본 생성"""
        # 쇼츠 영상인지 확인
        if self.video_type == "쇼츠":
            QMessageBox.warning(self, "경고", "쇼츠영상으로는 롱폼 대본을 생성할 수 없습니다.")
            return

        translated_text = self.translated_script.toPlainText().strip()
        if not translated_text:
            QMessageBox.warning(self, "경고", "번역된 스크립트가 없습니다.")
            return

        gemini_api_key = APIKeyManager.load_gemini_api_key()
        if not gemini_api_key:
            QMessageBox.warning(self, "오류", "Gemini API 키를 먼저 설정해주세요.")
            return

        # 롱폼 대본 생성 중 표시 (애니메이션 없음)
        self.script_status_label.setText("롱폼 대본 생성 중...")

        self.shorts_btn.setEnabled(False)
        if hasattr(self, 'longform_btn'):
            self.longform_btn.setEnabled(False)
        self.script_status_label.setText("롱폼 대본 생성 중...")

        try:
            # Gemini API로 롱폼 대본 생성
            longform_script = self.generate_longform_with_gemini(gemini_api_key, translated_text)

            self.longform_script.setPlainText(longform_script)
            self.script_status_label.setText("✅ 롱폼 대본 생성 완료")
            self.script_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")

            # 복사하기 버튼 표시
            self.copy_longform_btn.setVisible(True)

        except Exception as e:
            self.script_status_label.setText("❌ 롱폼 대본 생성 실패")
            self.script_status_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
            QMessageBox.critical(self, "오류", f"롱폼 대본 생성 중 오류가 발생했습니다:\n{str(e)}")

        finally:
            self.shorts_btn.setEnabled(True)
            if hasattr(self, 'longform_btn'):
                self.longform_btn.setEnabled(True)

    def generate_longform_with_gemini(self, api_key: str, content: str) -> str:
        """Gemini API로 롱폼 대본 생성"""
        try:
            import requests

            # API 키가 비어있는지 확인
            if not api_key or api_key.strip() == "":
                return f"[롱폼 대본 기능 테스트]\n\n원본 내용:\n{content[:200]}...\n\n※ 실제 Gemini API 연동을 위해서는 유효한 API 키가 필요합니다.\nGoogle AI Studio에서 무료 API 키를 발급받으세요."

            # 저장된 롱폼 지침 불러오기
            shorts_instructions, longform_instructions = self.load_script_instructions()

            # 롱폼 대본 생성을 위한 프롬프트
            base_prompt = "스크립트 내용을 참고해서 다른 구성으로 유튜브용 롱폼 대본을 만들어줘 효과음 이런거 다빼고 순수하게 대사만 만들어줘"

            if longform_instructions.strip():
                prompt = f"{base_prompt}\n\n추가 지침:\n{longform_instructions}"
            else:
                prompt = base_prompt

            # 무료 모델들을 순서대로 시도
            models_to_try = [
                "gemini-1.5-flash",  # 무료 모델
                "gemini-1.5-flash-latest",  # 최신 무료 모델
                "gemini-1.5-flash-8b"  # 더 빠른 무료 모델
            ]

            last_error = None

            for model in models_to_try:
                try:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

                    headers = {
                        'Content-Type': 'application/json',
                    }

                    data = {
                        "contents": [
                            {
                                "parts": [
                                    {
                                        "text": f"{prompt}\n\n원본 스크립트:\n{content}"
                                    }
                                ]
                            }
                        ]
                    }

                    # API 요청
                    response = requests.post(
                        f"{url}?key={api_key}",
                        headers=headers,
                        json=data,
                        timeout=30
                    )

                    if response.status_code == 200:
                        result = response.json()
                        if 'candidates' in result and len(result['candidates']) > 0:
                            generated_text = result['candidates'][0]['content']['parts'][0]['text']
                            # 대본 텍스트의 줄바꿈 처리
                            generated_text = generated_text.replace('. ', '.\n').replace('? ', '?\n').replace('! ', '!\n')
                            return generated_text
                        else:
                            last_error = "응답에서 생성된 텍스트를 찾을 수 없습니다"
                            continue
                    else:
                        last_error = f"API 응답 오류 (모델: {model}): {response.status_code} - {response.text}"
                        continue

                except Exception as e:
                    last_error = f"모델 {model} 호출 실패: {str(e)}"
                    continue

            # 모든 모델 시도 실패
            raise Exception(f"모든 Gemini 모델 호출에 실패했습니다. 마지막 오류: {last_error}")

        except Exception as e:
            raise Exception(f"롱폼 대본 생성 실패: {str(e)}")

    def copy_longform_script(self):
        """롱폼 대본 클립보드에 복사"""
        longform_text = self.longform_script.toPlainText().strip()
        if not longform_text:
            QMessageBox.warning(self, "경고", "복사할 롱폼 대본이 없습니다.")
            return

        try:
            from PySide6.QtGui import QClipboard
            clipboard = QApplication.clipboard()
            clipboard.setText(longform_text)

            # 성공 메시지 표시
            self.script_status_label.setText("✅ 클립보드에 복사되었습니다")
            self.script_status_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")

            # 3초 후 원래 상태로 복원
            QTimer.singleShot(3000, lambda: self.script_status_label.setText("✅ 롱폼 대본 생성 완료"))

        except Exception as e:
            QMessageBox.critical(self, "오류", f"클립보드 복사 중 오류가 발생했습니다:\n{str(e)}")

    def export_script(self):
        """스크립트 내보내기"""
        original_text = self.original_script.toPlainText()
        translated_text = self.translated_script.toPlainText()

        if not original_text and not translated_text:
            QMessageBox.warning(self, "경고", "내보낼 스크립트가 없습니다.")
            return

        from PySide6.QtWidgets import QFileDialog

        file_path, _ = QFileDialog.getSaveFileName(
            self, "스크립트 저장",
            f"script_{self.video_id}.txt",
            "Text Files (*.txt);;All Files (*)"
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(f"YouTube 스크립트 내보내기\n")
                    f.write(f"영상 제목: {self.video_title}\n")
                    f.write(f"영상 URL: {self.video_url}\n")
                    f.write("=" * 50 + "\n\n")

                    if original_text:
                        f.write("원본 스크립트:\n")
                        f.write(original_text)
                        f.write("\n\n")

                    if translated_text:
                        f.write("번역된 스크립트:\n")
                        f.write(translated_text)

                QMessageBox.information(self, "완료", f"스크립트가 저장되었습니다:\n{file_path}")

            except Exception as e:
                QMessageBox.critical(self, "오류", f"파일 저장 중 오류가 발생했습니다:\n{str(e)}")

class SubscriptionDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.subscriptions = []
        self.init_ui()
        self.load_saved_channel_url()
        
    def init_ui(self):
        self.setWindowTitle('구독 채널 선택')
        self.setGeometry(200, 200, 700, 600)
        
        layout = QVBoxLayout(self)
        
        # 상단 설명
        info_label = QLabel("내 채널 URL을 입력하여 구독 채널 목록을 불러오세요")
        info_label.setStyleSheet("QLabel { font-weight: bold; margin-bottom: 5px; }")
        layout.addWidget(info_label)
        
        # 내 채널 URL 입력 영역
        url_group = QGroupBox("내 채널 URL 입력")
        url_layout = QVBoxLayout(url_group)
        
        # 도움말
        help_text = QTextBrowser()
        help_text.setMaximumHeight(80)
        help_text.setHtml("""
        <p><b>채널 URL 예시:</b></p>
        <ul>
        <li>https://www.youtube.com/channel/UC_x5XG1OV2P6uZZ5FSM9Ttw</li>
        </ul>
        """)
        url_layout.addWidget(help_text)
        
        self.channel_url_input = QLineEdit()
        self.channel_url_input.setPlaceholderText("내 채널의 URL을 입력하세요 (예: https://www.youtube.com/channel/UC_x5XG1OV2P6uZZ5FSM9Ttw)")
        url_layout.addWidget(self.channel_url_input)
        
        # 구독 목록 불러오기 버튼
        btn_layout = QHBoxLayout()
        self.load_subscriptions_btn = QPushButton("구독 목록 불러오기")
        self.load_subscriptions_btn.clicked.connect(self.load_subscriptions)
        btn_layout.addWidget(self.load_subscriptions_btn)
        
        
        url_layout.addLayout(btn_layout)
        
        layout.addWidget(url_group)
        
        # 구독 채널 목록 표시 영역
        subscriptions_group = QGroupBox("구독 채널 목록")
        subscriptions_layout = QVBoxLayout(subscriptions_group)
        
        # 스크롤 영역으로 채널 목록 표시
        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        self.subscriptions_layout = QVBoxLayout(scroll_widget)
        
        self.channel_checkboxes = []
        
        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        subscriptions_layout.addWidget(scroll_area)
        
        # 전체 선택/해제 버튼
        button_layout = QHBoxLayout()
        self.select_all_btn = QPushButton("전체 선택")
        self.select_all_btn.clicked.connect(self.select_all)
        button_layout.addWidget(self.select_all_btn)
        
        self.deselect_all_btn = QPushButton("전체 해제")
        self.deselect_all_btn.clicked.connect(self.deselect_all)
        button_layout.addWidget(self.deselect_all_btn)
        
        button_layout.addStretch()
        subscriptions_layout.addLayout(button_layout)
        
        layout.addWidget(subscriptions_group)
        
        # 하단 버튼
        bottom_layout = QHBoxLayout()
        
        save_button = QPushButton("저장 후 확인")
        save_button.clicked.connect(self.save_and_accept)
        bottom_layout.addWidget(save_button)
        
        cancel_button = QPushButton("취소")
        cancel_button.clicked.connect(self.reject)
        bottom_layout.addWidget(cancel_button)
        
        layout.addLayout(bottom_layout)
        
        # 초기화 시 저장된 채널 ID로부터 자동으로 구독 목록 로드
        QTimer.singleShot(100, self.load_channels_from_saved_ids)
    
    def save_and_accept(self):
        """선택된 채널 ID들을 저장하고 다이얼로그를 닫기"""
        selected_ids = self.get_selected_channel_ids()
        if selected_ids:
            try:
                APIKeyManager.save_channel_ids(selected_ids)
                QMessageBox.information(self, "저장 완료", f"{len(selected_ids)}개의 채널이 저장되었습니다.")
                self.accept()
            except Exception as e:
                QMessageBox.critical(self, "저장 오류", f"채널 저장 중 오류가 발생했습니다:\n{str(e)}")
        else:
            QMessageBox.warning(self, "경고", "선택된 채널이 없습니다.")
    
    
    def load_channels_from_saved_ids(self):
        """저장된 채널 ID들로부터 자동으로 구독 목록 생성"""
        try:
            saved_ids = APIKeyManager.load_channel_ids()
            if not saved_ids:
                return
            
            api_key = APIKeyManager.load_api_key()
            if not api_key:
                return
            
            analyzer = YouTubeAnalyzer(api_key)
            channels_info = analyzer.get_channels_info_by_ids(saved_ids)
            
            # 구독 목록 초기화 및 생성
            self.subscriptions = []
            for channel in channels_info:
                self.subscriptions.append({
                    'channel_id': channel['channel_id'],
                    'channel_title': channel['channel_title'],
                    'description': channel.get('description', ''),
                    'thumbnail': channel.get('thumbnail', ''),
                    'published_at': ''  # 직접 입력이므로 구독일은 없음
                })
            
            self.update_subscriptions_list()
            
        except Exception as e:
            # 오류 발생 시 무시 (사용자에게 별도 알림 없음)
            pass
    
    def load_saved_channel_url(self):
        """저장된 내 채널 URL 불러오기"""
        try:
            saved_url = APIKeyManager.load_my_channel_url()
            if saved_url:
                self.channel_url_input.setText(saved_url)
                # 자동으로 구독 목록 불러오기
                QTimer.singleShot(100, self.load_subscriptions)
        except Exception:
            pass
    
    def load_subscriptions(self):
        """내 채널의 구독 목록 불러오기 또는 채널 ID 직접 입력 모드로 전환"""
        channel_url = self.channel_url_input.text().strip()
        
        if not channel_url:
            QMessageBox.warning(self, "경고", "내 채널 URL을 입력해주세요.")
            return
        
        try:
            api_key = APIKeyManager.load_api_key()
            if not api_key:
                QMessageBox.warning(self, "경고", "먼저 YouTube API 키를 설정해주세요.")
                return
            
            self.load_subscriptions_btn.setEnabled(False)
            self.load_subscriptions_btn.setText("불러오는 중...")
            
            # 이전 subscriptions 초기화로 다른 채널 링크 혼입 방지
            self.subscriptions = []
            
            analyzer = YouTubeAnalyzer(api_key)
            self.subscriptions = analyzer.get_channel_subscriptions(channel_url)
            
            # 내 채널 URL 저장 (최초 입력시)
            APIKeyManager.save_my_channel_url(channel_url)
            
            self.update_subscriptions_list()
            
        except Exception as e:
            error_msg = str(e)
            
            # 구독 목록이 비공개인 경우 안내 메시지
            if "비공개" in error_msg or "접근 권한" in error_msg or "forbidden" in error_msg.lower():
                QMessageBox.information(
                    self, 
                    "구독 목록 접근 불가", 
                    "구독 목록이 비공개로 설정되어 있습니다.\n\n"
                    "YouTube에서 구독 목록을 공개로 설정하려면:\n\n"
                    "1. YouTube → 설정 → 개인정보 보호\n"
                    "2. '구독' 항목을 '공개'로 설정\n"
                    "3. 다시 시도해보세요\n\n"
                    "또는 관심 채널의 ID를 직접 저장하여 사용할 수 있습니다."
                )
            else:
                QMessageBox.critical(self, "오류", f"구독 목록을 불러오는 중 오류가 발생했습니다:\n{error_msg}")
        finally:
            self.load_subscriptions_btn.setEnabled(True)
            self.load_subscriptions_btn.setText("구독 목록 불러오기")
    
    def update_subscriptions_list(self):
        """구독 채널 목록 UI 업데이트"""
        # 기존 체크박스 제거
        for checkbox in self.channel_checkboxes:
            checkbox.deleteLater()
        self.channel_checkboxes.clear()
        
        if not self.subscriptions:
            no_subscriptions_label = QLabel("구독 중인 채널이 없거나 구독 목록이 비공개입니다.")
            no_subscriptions_label.setStyleSheet("QLabel { color: #666; font-style: italic; }")
            self.subscriptions_layout.addWidget(no_subscriptions_label)
            return
        
        # 저장된 채널 ID 목록 가져오기
        saved_channel_ids = APIKeyManager.load_channel_ids()
        
        # 새 체크박스 생성
        for subscription in self.subscriptions:
            checkbox = QCheckBox()
            checkbox.setText(f"{subscription['channel_title']}")
            
            # 저장된 채널만 체크, 없으면 모두 체크
            if saved_channel_ids:
                checkbox.setChecked(subscription['channel_id'] in saved_channel_ids)
            else:
                checkbox.setChecked(True)  # 최초 로딩 시에만 전체 체크
                
            checkbox.setToolTip(f"채널 ID: {subscription['channel_id']}\n{subscription.get('description', '')}")
            
            # 채널 정보를 체크박스에 저장
            checkbox.subscription_data = subscription
            
            self.channel_checkboxes.append(checkbox)
            self.subscriptions_layout.addWidget(checkbox)
    
    def select_all(self):
        """전체 선택"""
        for checkbox in self.channel_checkboxes:
            checkbox.setChecked(True)
    
    def deselect_all(self):
        """전체 해제"""
        for checkbox in self.channel_checkboxes:
            checkbox.setChecked(False)
    
    def get_selected_channel_ids(self):
        """선택된 채널 ID 목록 반환"""
        selected_ids = []
        for checkbox in self.channel_checkboxes:
            if checkbox.isChecked():
                selected_ids.append(checkbox.subscription_data['channel_id'])
        return selected_ids
    
    def get_selected_subscriptions_info(self):
        """선택된 구독 채널 정보 목록 반환"""
        selected_subscriptions = []
        for checkbox in self.channel_checkboxes:
            if checkbox.isChecked():
                selected_subscriptions.append(checkbox.subscription_data)
        return selected_subscriptions
    
    def save_and_accept(self):
        """선택된 채널 ID들을 저장하고 대화상자 닫기"""
        if not self.subscriptions:
            QMessageBox.warning(self, "경고", "먼저 '구독 목록 불러오기' 버튼을 눌러주세요.")
            return
            
        selected_ids = self.get_selected_channel_ids()
        if not selected_ids:
            QMessageBox.warning(self, "경고", "최소 하나의 구독 채널을 선택해주세요.")
            return
        
        # 채널 ID 목록 저장
        if APIKeyManager.save_channel_ids(selected_ids):
            self.accept()
        else:
            QMessageBox.critical(self, "오류", "구독 채널 정보 저장에 실패했습니다.")


class OnboardingDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('시돈띵의 YouTube Hot Finder - 시작하기')
        self.setFixedSize(650, 750)
        self.setStyleSheet("""
            QDialog {
                background-color: #2c3e50;
            }
            QLabel {
                color: #ffffff;
            }
            .title {
                font-size: 20px;
                font-weight: bold;
                color: #e74c3c;
                margin: 10px;
            }
            .section-title {
                font-size: 16px;
                font-weight: bold;
                color: #3498db;
                margin-top: 15px;
                margin-bottom: 5px;
            }
            .content {
                font-size: 13px;
                line-height: 1.5;
                color: #ffffff;
                margin-left: 10px;
            }
            .highlight {
                color: #e74c3c;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton {
                background-color: #e74c3c;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                font-weight: bold;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #c0392b;
            }
            QCheckBox {
                font-size: 12px;
                color: #ffffff;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # 메인 타이틀
        title_label = QLabel("🎯 시돈띵의 YouTube Hot Finder")
        title_label.setProperty("class", "title")
        title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_label)

        # 스크롤 영역
        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)

        # 주요 기능 섹션
        features_title = QLabel("📈 주요 기능")
        features_title.setProperty("class", "section-title")
        scroll_layout.addWidget(features_title)

        features_content = QLabel("""<b>1. 실시간 인기 영상 분석</b><br>
   • 키워드 검색량과 조회수를 분석하여 가장 많이 시청되는 영상을 벤치마킹<br>
   • 트렌드 파악으로 콘텐츠 기획 속도 향상<br><br>

<b>2. 단기간 조회수 인사이트 제공</b><br>
   • 구독자는 적지만 높은 조회수를 기록한 영상을 찾아 빠른 성장 아이디어 제공<br>
   • 경쟁 채널 분석으로 단기간 조회수 확보 전략 수립<br><br>

<b>3. 외국 영상 대본 번역 & AI 대본 생성</b><br>
   • 해외 영상을 검색 후 스크립트를 자동 번역<br>
   • 한국어 롱폼·쇼츠 대본 제작 지원 (Gemini AI 활용)<br>
   • 글로벌 콘텐츠 활용으로 차별화된 콘텐츠 제작 가능""")
        features_content.setProperty("class", "content")
        features_content.setTextFormat(Qt.RichText)
        features_content.setWordWrap(True)
        scroll_layout.addWidget(features_content)

        # 사용 방법 섹션
        usage_title = QLabel("🚀 사용 방법")
        usage_title.setProperty("class", "section-title")
        scroll_layout.addWidget(usage_title)

        api_notice = QLabel("⚠️ 우선 API 키 설정을 하셔야 합니다!")
        api_notice.setProperty("class", "highlight")
        api_notice.setAlignment(Qt.AlignCenter)
        scroll_layout.addWidget(api_notice)

        api_info = QLabel("🔧 최초 1회만 설정 하시면 됩니다")
        api_info.setProperty("class", "info-text")
        api_info.setAlignment(Qt.AlignCenter)
        scroll_layout.addWidget(api_info)

        usage_content = QLabel("""<b>기본 사용 단계:</b><br><br>

<b>1. API 키 설정</b><br>
   - YouTube Data API, Google Translate API, Gemini API<br><br>

<b>2. 검색 키워드 입력</b><br>
   - 분석하고 싶은 키워드<br><br>

<b>3. 국가·언어 선택</b><br>
   - 대상 국가 및 언어 설정<br><br>

<b>4. 최소 조회수 필터 설정</b><br>
   - 원하는 최소 조회수<br><br>

<b>5. 최대 검색결과 수 지정</b><br>
   - 최대 50개까지<br><br>

<b>6. 검색 기간 설정</b><br>
   - 최대 60일까지<br><br>

<b>7. 시간당 조회수(VPH) 설정</b><br>
   - 인기도 측정 기준<br><br>

<b>8. 영상 형태 선택</b><br>
   - 롱폼, 쇼츠 등<br><br>

<b>고급 기능:</b><br><br>

<b>9. 스크립트 편집</b><br>
   - 영상 자막 추출 및 번역<br><br>

<b>10. AI 대본 생성</b><br>
    - 쇼츠/롱폼 맞춤 대본 자동 생성<br><br>

<b>11. 구독 채널 분석</b><br>
    - 내 구독 채널들의 영상 분석<br><br>

<b>12. Excel/CSV 내보내기</b><br>
    - 분석 결과 데이터 저장""")
        usage_content.setProperty("class", "content")
        usage_content.setTextFormat(Qt.RichText)
        usage_content.setWordWrap(True)
        scroll_layout.addWidget(usage_content)

        # 기대 효과 섹션
        effects_title = QLabel("💡 기대 효과")
        effects_title.setProperty("class", "section-title")
        scroll_layout.addWidget(effects_title)

        effects_content = QLabel("""<b>1. 트렌드 파악</b><br>
   → 콘텐츠 기획 속도 향상<br><br>

<b>2. 경쟁 채널 분석</b><br>
   → 단기간 조회수 확보 전략<br><br>

<b>3. 글로벌 콘텐츠 활용</b><br>
   → 차별화된 콘텐츠 제작<br><br>

<b>4. AI 대본 생성</b><br>
   → 효율적인 콘텐츠 제작 워크플로우<br><br>

<b>5. 데이터 기반 의사결정</b><br>
   → 성공 확률 높은 콘텐츠 선택""")
        effects_content.setProperty("class", "content")
        effects_content.setTextFormat(Qt.RichText)
        effects_content.setWordWrap(True)
        scroll_layout.addWidget(effects_content)

        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        layout.addWidget(scroll_area)

        # 하단 체크박스와 버튼
        bottom_layout = QVBoxLayout()

        # 체크박스
        self.dont_show_today_checkbox = QCheckBox("오늘은 이 창을 열지 않기")
        bottom_layout.addWidget(self.dont_show_today_checkbox)

        # 버튼 레이아웃
        button_layout = QHBoxLayout()

        # API 키 설정 버튼
        api_key_button = QPushButton("🔑 API 키 설정하기")
        api_key_button.clicked.connect(self.open_api_key_dialog)
        button_layout.addWidget(api_key_button)

        # 시작하기 버튼
        start_button = QPushButton("🚀 시작하기")
        start_button.clicked.connect(self.accept)
        button_layout.addWidget(start_button)

        # 닫기 버튼
        close_button = QPushButton("❌ 닫기")
        close_button.clicked.connect(self.close_dialog)
        button_layout.addWidget(close_button)

        bottom_layout.addLayout(button_layout)
        layout.addLayout(bottom_layout)

    def open_api_key_dialog(self):
        """API 키 설정 다이얼로그 열기"""
        api_dialog = APIKeyDialog(self)
        api_dialog.exec()

    def close_dialog(self):
        """다이얼로그 닫기 (체크박스 상태 저장)"""
        if self.dont_show_today_checkbox.isChecked():
            # 온보딩 스킵 설정 저장
            APIKeyManager.save_onboarding_skip_setting(True)
        self.reject()


class AnalysisWorker(QThread):
    progress_updated = Signal(int)
    result_ready = Signal(list)
    error_occurred = Signal(str)
    
    def __init__(self, api_key: str, keyword: str, settings: Dict, selected_channel_ids: List[str] = None, is_subscription_search: bool = False):
        super().__init__()
        self.api_key = api_key
        self.keyword = keyword
        self.settings = settings
        self.selected_channel_ids = selected_channel_ids or []
        self.is_subscription_search = is_subscription_search
        self.is_cancelled = False
    
    def run(self):
        try:
            analyzer = YouTubeAnalyzer(self.api_key)
            self.progress_updated.emit(10)
            
            if self.is_cancelled:
                return
            
            published_after = datetime.now() - timedelta(days=self.settings['days_range'])
            
            self.progress_updated.emit(30)
            
            # 구독 채널 모드인지 확인
            if self.is_subscription_search and self.selected_channel_ids:
                # 구독 채널에서 키워드 무관 인기 영상 검색
                results = analyzer.search_videos_from_subscribed_channels(
                    subscribed_channel_ids=self.selected_channel_ids,
                    max_results=self.settings['max_results'],
                    region_code=self.settings['region_code'],
                    language=self.settings['language'],
                    published_after=published_after
                )
            elif self.selected_channel_ids:
                # 선택된 채널에서 키워드 검색
                results = analyzer.search_videos_by_channels(
                    keyword=self.keyword,
                    channel_ids=self.selected_channel_ids,
                    max_results=self.settings['max_results'],
                    region_code=self.settings['region_code'],
                    language=self.settings['language'],
                    published_after=published_after
                )
            else:
                # 일반 검색
                results = analyzer.search_videos(
                    keyword=self.keyword,
                    max_results=self.settings['max_results'],
                    region_code=self.settings['region_code'],
                    language=self.settings['language'],
                    published_after=published_after
                )
            
            if self.is_cancelled:
                return
            
            self.progress_updated.emit(80)
            
            # 필터링 적용
            filtered_results = []
            for r in results:
                # 기본 필터 (조회수, 시간당 조회수)
                if (r['view_count'] >= self.settings['min_views'] 
                    and r['hourly_views'] >= self.settings['min_hourly_views']):
                    
                    # 영상 형태 필터
                    is_short = r.get('is_short', False)
                    include_video = False
                    
                    # 쇼츠 체크
                    if self.settings.get('include_shorts', True) and is_short:
                        include_video = True
                    
                    # 롱폼 체크 (쇼츠가 아닌 영상)
                    if self.settings.get('include_longform', True) and not is_short:
                        include_video = True
                    
                    if include_video:
                        filtered_results.append(r)
            
            self.progress_updated.emit(100)
            self.result_ready.emit(filtered_results)
            
        except Exception as e:
            self.error_occurred.emit(str(e))
    
    def cancel(self):
        self.is_cancelled = True

class YouTubeHotFinder(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings('YouTubeHotFinder', 'Settings')
        self.results = []
        self.worker = None
        self.thumbnail_tooltip = ThumbnailTooltip()
        self.tooltip_timer = QTimer()
        self.tooltip_timer.setSingleShot(True)
        self.tooltip_timer.timeout.connect(self.hide_thumbnail_tooltip)
        self.subscriptions = []  # 구독 채널 목록
        self.selected_channel_ids = []  # 선택된 채널 ID 목록
        self.init_ui()
        self.load_settings()

        # 로딩 오버레이 초기화 (UI 생성 후)
        self.loading_overlay = LoadingOverlay(self)
        self.loading_overlay.hide()

        # 온보딩 다이얼로그 표시 (첫 실행 시 또는 설정에 따라)
        QTimer.singleShot(500, self.show_onboarding_if_needed)
        
    def init_ui(self):
        self.setWindowTitle('시돈띵의 YouTube Hot Finder')
        self.setGeometry(100, 100, 1400, 800)

        # 파비콘 설정 (PyInstaller 환경 고려)
        icon_path = 'android-icon-48x48.png'
        if hasattr(sys, '_MEIPASS'):
            icon_path = os.path.join(sys._MEIPASS, 'android-icon-48x48.png')
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

        # 메뉴바 설정
        self.create_menu_bar()
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        
        # 로고 및 제목 영역
        header_layout = QHBoxLayout()
        
        # 로고 추가 (PyInstaller 환경 고려)
        logo_path = 'white@2x.png'
        if hasattr(sys, '_MEIPASS'):
            logo_path = os.path.join(sys._MEIPASS, 'white@2x.png')
        if os.path.exists(logo_path):
            logo_label = QLabel()
            logo_pixmap = QPixmap(logo_path)
            logo_label.setPixmap(logo_pixmap.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            header_layout.addWidget(logo_label)
        
        # 제목
        title_label = QLabel("시돈띵의 YouTube Hot Finder")
        title_font = QFont()
        title_font.setPointSize(18)
        title_font.setBold(True)
        title_label.setFont(title_font)
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()

        # 사용법 보기 버튼 추가 (우측 상단)
        help_button = QPushButton("사용법 보기")
        help_button.setFixedSize(100, 30)
        help_button.clicked.connect(self.show_onboarding_dialog)
        help_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        header_layout.addWidget(help_button)

        layout.addLayout(header_layout)
        
        # 상단 설정 패널
        settings_splitter = QSplitter(Qt.Horizontal)
        
        # 좌측 설정 패널
        left_group = QGroupBox("검색 설정")
        left_layout = QVBoxLayout(left_group)
        
        # 채널 랭크명
        left_layout.addWidget(QLabel("채널 카테고리:"))
        self.category_combo = QComboBox()
        self.category_combo.addItems([
            "전체", "음악", "게임", "교육", "엔터테인먼트", 
            "스포츠", "과학기술", "뉴스", "요리", "여행", "구독채널"
        ])
        left_layout.addWidget(self.category_combo)
        
        # 최근 게시글 조회 범위
        left_layout.addWidget(QLabel("최대 검색 결과 수:"))
        self.max_results_spin = QSpinBox()
        self.max_results_spin.setRange(1, 50)
        self.max_results_spin.setValue(10)
        left_layout.addWidget(self.max_results_spin)
        
        # 게시된 지난 경과 수
        left_layout.addWidget(QLabel("검색 기간 (일):"))
        self.days_range_spin = QSpinBox()
        self.days_range_spin.setRange(1, 60)
        self.days_range_spin.setValue(10)
        left_layout.addWidget(self.days_range_spin)
        
        # 최소 시간당 조회수
        left_layout.addWidget(QLabel("최소 시간당 조회수:"))
        self.min_hourly_views_spin = QDoubleSpinBox()
        self.min_hourly_views_spin.setRange(0, 100000)
        self.min_hourly_views_spin.setValue(600.0)
        left_layout.addWidget(self.min_hourly_views_spin)
        
        # API 잔여량 표시
        left_layout.addWidget(QLabel("API 잔여량:"))
        self.api_quota_label = QLabel("확인 중...")
        self.api_quota_label.setStyleSheet("QLabel { color: #666; font-size: 11px; }")
        left_layout.addWidget(self.api_quota_label)
        
        # API 잔여량 새로고침 버튼
        self.refresh_quota_btn = QPushButton("잔여량 새로고침")
        self.refresh_quota_btn.clicked.connect(self.refresh_api_quota)
        self.refresh_quota_btn.setMaximumWidth(120)
        left_layout.addWidget(self.refresh_quota_btn)
        
        # 영상 형태 필터
        left_layout.addWidget(QLabel("영상 형태:"))
        self.longform_checkbox = QCheckBox("롱폼")
        self.longform_checkbox.setChecked(True)
        left_layout.addWidget(self.longform_checkbox)
        
        self.shorts_checkbox = QCheckBox("쇼츠")
        self.shorts_checkbox.setChecked(True)
        left_layout.addWidget(self.shorts_checkbox)
        
        settings_splitter.addWidget(left_group)
        
        # 우측 설정 패널
        right_group = QGroupBox("키워드 설정")
        right_layout = QVBoxLayout(right_group)
        
        # 키워드 입력
        right_layout.addWidget(QLabel("검색 키워드:"))
        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText("분석할 키워드를 입력하세요")
        right_layout.addWidget(self.keyword_input)
        
        # 국가 설정
        right_layout.addWidget(QLabel("국가:"))
        self.region_combo = QComboBox()
        self.region_combo.addItems(["KR", "US", "JP", "GB", "DE", "FR"])
        right_layout.addWidget(self.region_combo)
        
        # 언어 설정
        right_layout.addWidget(QLabel("언어:"))
        self.language_combo = QComboBox()
        self.language_combo.addItems(["ko", "en", "ja", "zh", "de", "fr"])
        right_layout.addWidget(self.language_combo)
        
        # 최소 조회수
        right_layout.addWidget(QLabel("최소 조회수:"))
        self.min_views_spin = QSpinBox()
        self.min_views_spin.setRange(0, 10000000)
        self.min_views_spin.setValue(20000)
        right_layout.addWidget(self.min_views_spin)
        
        # 채널별 영상정보 보기
        self.show_channel_info_check = QCheckBox("채널별 상세정보 표시")
        right_layout.addWidget(self.show_channel_info_check)
        
        settings_splitter.addWidget(right_group)
        
        layout.addWidget(settings_splitter)
        
        # 컨트롤 버튼
        button_layout = QHBoxLayout()
        
        self.search_btn = QPushButton("검색 시작")
        self.search_btn.clicked.connect(self.start_search)
        self.search_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
            QPushButton:pressed {
                background-color: #0D47A1;
            }
            QPushButton:disabled {
                background-color: #CCCCCC;
                color: #666666;
            }
        """)
        button_layout.addWidget(self.search_btn)
        
        self.stop_btn = QPushButton("중단")
        self.stop_btn.clicked.connect(self.stop_search)
        self.stop_btn.setEnabled(False)
        button_layout.addWidget(self.stop_btn)
        
        self.save_settings_btn = QPushButton("설정 저장")
        self.save_settings_btn.clicked.connect(self.save_settings)
        button_layout.addWidget(self.save_settings_btn)
        
        self.reset_btn = QPushButton("초기화")
        self.reset_btn.clicked.connect(self.reset_settings)
        button_layout.addWidget(self.reset_btn)
        
        self.api_key_btn = QPushButton("API 키 설정")
        self.api_key_btn.clicked.connect(self.setup_api_key)
        button_layout.addWidget(self.api_key_btn)
        
        self.subscriptions_btn = QPushButton("구독 채널 선택")
        self.subscriptions_btn.clicked.connect(self.show_subscriptions)
        button_layout.addWidget(self.subscriptions_btn)

        self.script_instructions_btn = QPushButton("스크립트 지침설정")
        self.script_instructions_btn.clicked.connect(self.show_script_instructions)
        button_layout.addWidget(self.script_instructions_btn)
        
        layout.addLayout(button_layout)
        
        # 진행률 표시
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # 결과 테이블
        self.create_results_table()
        layout.addWidget(self.results_table)
        
        # 하단 컨트롤
        bottom_layout = QHBoxLayout()
        
        self.export_excel_btn = QPushButton("Excel로 저장")
        self.export_excel_btn.clicked.connect(self.export_to_excel)
        bottom_layout.addWidget(self.export_excel_btn)
        
        self.export_csv_btn = QPushButton("CSV로 저장")
        self.export_csv_btn.clicked.connect(self.export_to_csv)
        bottom_layout.addWidget(self.export_csv_btn)
        
        # API 키 상태 표시
        self.api_status_label = QLabel("API 키: 미설정")
        bottom_layout.addWidget(self.api_status_label)
        
        layout.addLayout(bottom_layout)
        
        # 상태 표시
        self.status_text = QTextEdit()
        self.status_text.setMaximumHeight(100)
        self.status_text.setPlaceholderText("분석 상태가 여기에 표시됩니다...")
        layout.addWidget(self.status_text)
    
    def create_results_table(self):
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(11)
        self.results_table.setHorizontalHeaderLabels([
            "채널명", "제목", "업로드", "조회수", "시간당조회수",
            "구독자수", "좋아요/구독자수", "영상구분", "영상링크", "채널링크", "스크립트 편집"
        ])
        
        # 헤더 설정
        header = self.results_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)  # 채널명
        
        # 제목 컬럼 크기 제한 (윈도우 폭의 50% 이하)
        window_width = 1400  # 윈도우 기본 폭
        max_title_width = int(window_width * 0.5)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.resizeSection(1, min(300, max_title_width))  # 제목 컬럼 최대 크기 설정
        
        # 나머지 컬럼들 고정 크기
        header.resizeSection(2, 120)  # 업로드
        header.resizeSection(3, 100)  # 조회수
        header.resizeSection(4, 80)   # 시간당조회수
        header.resizeSection(5, 100)  # 구독자수
        header.resizeSection(6, 120)  # 좋아요/구독자수
        header.resizeSection(7, 60)   # 영상구분
        header.resizeSection(8, 80)   # 영상링크
        header.resizeSection(9, 80)   # 채널링크
        header.resizeSection(10, 100) # 스크립트 편집
        
        # 수평 스크롤바 활성화
        self.results_table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 정렬 비활성화 (커스텀 정렬 사용)
        self.results_table.setSortingEnabled(False)
        self.results_table.setAlternatingRowColors(True)
        self.results_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        # 테이블 클릭 이벤트 연결
        self.results_table.cellClicked.connect(self.on_table_cell_clicked)
        self.results_table.cellEntered.connect(self.on_table_cell_entered)
        self.results_table.setMouseTracking(True)
        
        # 마우스 이벤트 오버라이드를 위한 이벤트 필터 설치
        self.results_table.installEventFilter(self)
        
        # 헤더 클릭 이벤트 연결 (커스텀 정렬용)
        header.sectionClicked.connect(self.sort_table_column)

    def show_onboarding_if_needed(self):
        """필요한 경우 온보딩 다이얼로그 표시"""
        if APIKeyManager.should_show_onboarding():
            onboarding_dialog = OnboardingDialog(self)
            onboarding_dialog.exec()

    def show_onboarding_dialog(self):
        """사용법 보기 버튼을 통한 온보딩 다이얼로그 표시 (항상 표시)"""
        onboarding_dialog = OnboardingDialog(self)
        onboarding_dialog.exec()

    def setup_api_key(self):
        """API 키 설정 다이얼로그 열기"""
        dialog = APIKeyDialog(self)
        if dialog.exec() == QDialog.Accepted:
            # 화면에 난독화된 키 표시
            youtube_key = APIKeyManager.load_api_key()
            if youtube_key:
                obfuscated = APIKeyManager.obfuscate_key_display(youtube_key)
                self.api_status_label.setText(f"API 키: {obfuscated}")
                self.add_status_message("API 키가 저장되었습니다.")
                # API 할당량 새로고침
                self.refresh_api_quota()
    
    def start_search(self):
        # 로딩 애니메이션 시작
        self.loading_overlay.show_loading("검색 중...")

        # 로컬 파일에서 API 키 로드
        api_key = APIKeyManager.load_api_key()
        
        # 레거시 지원: 기존 레지스트리 키가 있다면 마이그레이션
        if not api_key:
            legacy_encrypted = self.settings.value('api_key_encrypted', '')
            legacy_plain = self.settings.value('api_key', '')
            
            if legacy_encrypted:
                # 기존 암호화 키 복호화 시도
                try:
                    machine_key = hashlib.sha256(f"{os.getlogin()}{os.environ.get('COMPUTERNAME', '')}".encode()).digest()[:32]
                    fernet_key = base64.urlsafe_b64encode(machine_key)
                    fernet = Fernet(fernet_key)
                    encrypted_bytes = base64.b64decode(legacy_encrypted.encode())
                    api_key = fernet.decrypt(encrypted_bytes).decode()
                except:
                    pass
            elif legacy_plain:
                api_key = legacy_plain
            
            # 마이그레이션 후 레거시 키 정리
            if api_key:
                if APIKeyManager.save_api_key(api_key):
                    self.settings.remove('api_key_encrypted')
                    self.settings.remove('api_key')
                    self.add_status_message("API 키가 로컬 파일로 마이그레이션되었습니다.")
        
        if not api_key:
            self.loading_overlay.hide_loading()
            QMessageBox.warning(self, "경고", "먼저 YouTube API 키를 설정해주세요.")
            return

        keyword = self.keyword_input.text().strip()
        if not keyword:
            self.loading_overlay.hide_loading()
            QMessageBox.warning(self, "경고", "검색할 키워드를 입력해주세요.")
            return
        
        # UI 상태 변경
        self.search_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # 검색 설정 수집
        search_settings = {
            'max_results': self.max_results_spin.value(),
            'days_range': self.days_range_spin.value(),
            'min_hourly_views': self.min_hourly_views_spin.value(),
            'min_views': self.min_views_spin.value(),
            'region_code': self.region_combo.currentText(),
            'language': self.language_combo.currentText(),
            'include_longform': self.longform_checkbox.isChecked(),
            'include_shorts': self.shorts_checkbox.isChecked(),
        }
        
        # 선택된 구독 채널 확인 및 구독채널 모드 처리
        selected_channels = []
        is_subscription_search = False
        
        if self.category_combo.currentText() == "구독채널":
            if not self.selected_channel_ids:
                QMessageBox.warning(self, "경고", "먼저 '구독 채널 선택' 버튼을 눌러 구독 채널을 선택해주세요.")
                self.search_btn.setEnabled(True)
                self.stop_btn.setEnabled(False)
                self.progress_bar.setVisible(False)
                return
            
            selected_channels = self.selected_channel_ids
            is_subscription_search = True
            
            # 구독채널 모드 경고 메시지
            self.add_status_message("⚠️ 구독채널 선택 시 키워드와 무관하게 검색됩니다.")
            self.add_status_message(f"구독채널 {len(selected_channels)}개에서 인기 영상을 검색합니다...")
        else:
            self.add_status_message(f"'{keyword}' 키워드로 분석을 시작합니다...")
        
        # 워커 스레드 시작 (애니메이션이 시작된 후 실행)
        self.worker = AnalysisWorker(api_key, keyword, search_settings, selected_channels, is_subscription_search)
        self.worker.progress_updated.connect(self.progress_bar.setValue)
        self.worker.result_ready.connect(self.handle_results)
        self.worker.error_occurred.connect(self.handle_error)

        # 애니메이션이 시작된 후 워커 스레드 시작
        QTimer.singleShot(100, self.worker.start)
    
    def stop_search(self):
        if self.worker:
            self.worker.cancel()
            self.worker.wait()

        # 로딩 애니메이션 중지
        self.loading_overlay.hide_loading()

        self.search_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        self.add_status_message("검색이 중단되었습니다.")
    
    def handle_results(self, results):
        # 로딩 애니메이션 중지
        self.loading_overlay.hide_loading()

        self.results = results
        self.populate_table(results)

        self.search_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)

        self.add_status_message(f"분석 완료: {len(results)}개의 영상을 찾았습니다.")

    def handle_error(self, error_message):
        # 로딩 애니메이션 중지
        self.loading_overlay.hide_loading()

        self.search_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
        
        # API 할당량 초과 오류인지 확인
        error_lower = error_message.lower()
        if ('quotaexceeded' in error_lower or 'quota' in error_lower) and '403' in error_message:
            # 친절한 API 할당량 초과 메시지 표시
            msg_box = QMessageBox(self)
            msg_box.setIcon(QMessageBox.Warning)
            msg_box.setWindowTitle("YouTube API 할당량 초과")
            msg_box.setText("YouTube API 일일 할당량을 모두 사용했습니다! 😅")
            msg_box.setInformativeText(
                "🕐 할당량은 매일 오전 9시(한국 시간, PDT 기준 자정)에 초기화됩니다.\n"
                "⏰ 내일 다시 이용해 주세요!\n\n"
                "💡 팁: Google Cloud Console에서 프로젝트의 할당량을 늘릴 수 있습니다.\n"
                "   (YouTube Data API v3 → 할당량 → 일일 할당량 증가 요청)"
            )
            msg_box.setStandardButtons(QMessageBox.Ok)
            msg_box.exec()
            
            self.add_status_message("⚠️ API 할당량 초과 - 내일 다시 이용 가능")
        else:
            # 일반 오류 메시지
            QMessageBox.critical(self, "오류", f"분석 중 오류가 발생했습니다:\n{error_message}")
            self.add_status_message(f"오류: {error_message}")
    
    def populate_table(self, results):
        self.results_table.setRowCount(len(results))
        
        for row, result in enumerate(results):
            # 안전한 값 처리
            channel_name = result.get('channel_name', 'N/A')
            title = result.get('title', 'N/A')
            upload_date = result.get('upload_date', 'N/A')
            view_count = result.get('view_count', 0)
            hourly_views = result.get('hourly_views', 0)
            subscriber_count = result.get('subscriber_count', 0)
            like_subscriber_ratio = result.get('like_subscriber_ratio', 0)
            
            self.results_table.setItem(row, 0, QTableWidgetItem(channel_name))
            self.results_table.setItem(row, 1, QTableWidgetItem(title))
            self.results_table.setItem(row, 2, QTableWidgetItem(upload_date))
            
            self.results_table.setItem(row, 3, QTableWidgetItem(f"{view_count:,}"))
            self.results_table.setItem(row, 4, QTableWidgetItem(f"{hourly_views:,.1f}"))
            self.results_table.setItem(row, 5, QTableWidgetItem(f"{subscriber_count:,}"))
            
            # 구독자수가 0인 경우 처리
            if subscriber_count > 0:
                ratio_text = f"{like_subscriber_ratio:.2f}%"
            else:
                ratio_text = "N/A"
            self.results_table.setItem(row, 6, QTableWidgetItem(ratio_text))
            
            # 영상구분 - 롱폼/쇼츠 구분
            duration_seconds = result.get('duration_seconds', 0)
            if duration_seconds > 0 and duration_seconds <= 60:
                video_type = "쇼츠"
                video_type_color = QColor(255, 100, 100)  # 빨간색
            else:
                video_type = "롱폼"
                video_type_color = QColor(100, 150, 255)  # 파란색

            video_type_item = QTableWidgetItem(video_type)
            video_type_item.setForeground(video_type_color)
            video_type_item.setTextAlignment(Qt.AlignCenter)
            if duration_seconds > 0:
                minutes = duration_seconds // 60
                seconds = duration_seconds % 60
                video_type_item.setToolTip(f"영상 길이: {minutes:02d}:{seconds:02d}")
            self.results_table.setItem(row, 7, video_type_item)

            # 영상링크 - 클릭 가능하도록 설정
            video_url = result.get('video_url', '')
            if video_url:
                video_link_item = QTableWidgetItem("🎬 영상보기")
                video_link_item.setData(Qt.UserRole, video_url)
                video_link_item.setForeground(QColor(0, 100, 255))
                video_link_item.setToolTip(video_url)
            else:
                video_link_item = QTableWidgetItem("N/A")
            self.results_table.setItem(row, 8, video_link_item)

            # 채널링크 - 클릭 가능하도록 설정
            channel_url = result.get('channel_url', '')
            if channel_url:
                channel_link_item = QTableWidgetItem("📺 채널보기")
                channel_link_item.setData(Qt.UserRole, channel_url)
                channel_link_item.setForeground(QColor(0, 100, 255))
                channel_link_item.setToolTip(channel_url)
            else:
                channel_link_item = QTableWidgetItem("N/A")
            self.results_table.setItem(row, 9, channel_link_item)

            # 스크립트 편집 버튼
            script_edit_item = QTableWidgetItem("📝 편집")
            script_edit_item.setData(Qt.UserRole, result.get('video_url', ''))
            script_edit_item.setForeground(QColor(0, 150, 0))
            script_edit_item.setToolTip("스크립트 편집하기")
            self.results_table.setItem(row, 10, script_edit_item)
        
        # 컬럼 크기가 저장되어 있지 않은 경우에만 자동 크기 조정
        if not hasattr(self, 'column_widths'):
            self.results_table.resizeColumnsToContents()
            # 제목 컬럼 최대 크기 제한
            try:
                max_title_width = int(self.width() * 0.5) if hasattr(self, 'width') else 700
                if self.results_table.columnWidth(1) > max_title_width:
                    self.results_table.setColumnWidth(1, int(max_title_width))
            except (ValueError, TypeError):
                pass
    
    def export_to_excel(self):
        if not self.results:
            QMessageBox.warning(self, "경고", "내보낼 데이터가 없습니다.")
            return

        file_path, _ = QFileDialog.getSaveFileName(
            self, "Excel 파일로 저장",
            f"youtube_analysis_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
            "Excel Files (*.xlsx)"
        )

        if file_path:
            try:
                # 검색결과와 동일한 형태로 데이터 구성
                export_data = []
                for result in self.results:
                    # 구독자수가 0인 경우 처리
                    subscriber_count = result.get('subscriber_count', 0)
                    like_subscriber_ratio = result.get('like_subscriber_ratio', 0)
                    if subscriber_count > 0:
                        ratio_text = f"{like_subscriber_ratio:.2f}%"
                    else:
                        ratio_text = "N/A"

                    # 영상구분 결정
                    duration_seconds = result.get('duration_seconds', 0)
                    video_type = "쇼츠" if duration_seconds > 0 and duration_seconds <= 60 else "롱폼"

                    export_data.append({
                        '채널명': result.get('channel_name', 'N/A'),
                        '제목': result.get('title', 'N/A'),
                        '업로드': result.get('upload_date', 'N/A'),
                        '조회수': f"{result.get('view_count', 0):,}",
                        '시간당조회수': f"{result.get('hourly_views', 0):,.1f}",
                        '구독자수': f"{subscriber_count:,}",
                        '좋아요/구독자수': ratio_text,
                        '영상구분': video_type,
                        '영상링크': result.get('video_url', ''),
                        '채널링크': result.get('channel_url', '')
                    })
                
                df = pd.DataFrame(export_data)
                df.to_excel(file_path, index=False, engine='openpyxl')
                self.add_status_message(f"Excel 파일이 저장되었습니다: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "오류", f"Excel 저장 중 오류가 발생했습니다:\n{e}")
    
    def export_to_csv(self):
        if not self.results:
            QMessageBox.warning(self, "경고", "내보낼 데이터가 없습니다.")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "CSV 파일로 저장", 
            f"youtube_analysis_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            "CSV Files (*.csv)"
        )
        
        if file_path:
            try:
                # 검색결과와 동일한 형태로 데이터 구성
                export_data = []
                for result in self.results:
                    # 구독자수가 0인 경우 처리
                    subscriber_count = result.get('subscriber_count', 0)
                    like_subscriber_ratio = result.get('like_subscriber_ratio', 0)
                    if subscriber_count > 0:
                        ratio_text = f"{like_subscriber_ratio:.2f}%"
                    else:
                        ratio_text = "N/A"

                    # 영상구분 결정
                    duration_seconds = result.get('duration_seconds', 0)
                    video_type = "쇼츠" if duration_seconds > 0 and duration_seconds <= 60 else "롱폼"

                    export_data.append({
                        '채널명': result.get('channel_name', 'N/A'),
                        '제목': result.get('title', 'N/A'),
                        '업로드': result.get('upload_date', 'N/A'),
                        '조회수': f"{result.get('view_count', 0):,}",
                        '시간당조회수': f"{result.get('hourly_views', 0):,.1f}",
                        '구독자수': f"{subscriber_count:,}",
                        '좋아요/구독자수': ratio_text,
                        '영상구분': video_type,
                        '영상링크': result.get('video_url', ''),
                        '채널링크': result.get('channel_url', '')
                    })
                
                df = pd.DataFrame(export_data)
                df.to_csv(file_path, index=False, encoding='utf-8-sig')
                self.add_status_message(f"CSV 파일이 저장되었습니다: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "오류", f"CSV 저장 중 오류가 발생했습니다:\n{e}")
    
    def save_settings(self):
        self.settings.setValue('keyword', self.keyword_input.text())
        self.settings.setValue('category', self.category_combo.currentText())
        self.settings.setValue('max_results', self.max_results_spin.value())
        self.settings.setValue('days_range', self.days_range_spin.value())
        self.settings.setValue('min_hourly_views', self.min_hourly_views_spin.value())
        self.settings.setValue('min_views', self.min_views_spin.value())
        self.settings.setValue('region_code', self.region_combo.currentText())
        self.settings.setValue('language', self.language_combo.currentText())
        self.settings.setValue('show_channel_info', self.show_channel_info_check.isChecked())
        
        # 컬럼 크기 저장
        self.save_column_widths()
        if hasattr(self, 'column_widths'):
            self.settings.setValue('column_widths', self.column_widths)
        
        self.add_status_message("설정이 저장되었습니다.")
    
    def load_settings(self):
        self.keyword_input.setText(self.settings.value('keyword', ''))
        
        category = self.settings.value('category', '전체')
        index = self.category_combo.findText(category)
        if index >= 0:
            self.category_combo.setCurrentIndex(index)
        
        self.max_results_spin.setValue(int(self.settings.value('max_results', 10)))
        self.days_range_spin.setValue(int(self.settings.value('days_range', 10)))
        self.min_hourly_views_spin.setValue(float(self.settings.value('min_hourly_views', 600.0)))
        self.min_views_spin.setValue(int(self.settings.value('min_views', 20000)))
        
        region = self.settings.value('region_code', 'KR')
        index = self.region_combo.findText(region)
        if index >= 0:
            self.region_combo.setCurrentIndex(index)
        
        language = self.settings.value('language', 'ko')
        index = self.language_combo.findText(language)
        if index >= 0:
            self.language_combo.setCurrentIndex(index)
        
        self.show_channel_info_check.setChecked(
            self.settings.value('show_channel_info', False, type=bool)
        )
        
        # API 키 상태 표시
        api_key = APIKeyManager.load_api_key()
        if api_key:
            obfuscated = APIKeyManager.obfuscate_key_display(api_key)
            self.api_status_label.setText(f"API 키: {obfuscated}")
            # API 할당량 새로고침
            QTimer.singleShot(500, self.refresh_api_quota)
        else:
            # 레거시 지원: 기존 레지스트리 키 확인
            legacy_encrypted = self.settings.value('api_key_encrypted', '')
            legacy_plain = self.settings.value('api_key', '')
            
            if legacy_encrypted or legacy_plain:
                self.api_status_label.setText("API 키: 마이그레이션 필요")
                self.api_quota_label.setText("검색 시 자동 마이그레이션됩니다")
            else:
                self.api_status_label.setText("API 키: 미설정")
                self.api_quota_label.setText("API 키 설정 필요")
        
        # 저장된 채널 ID 로드
        try:
            saved_channel_ids = APIKeyManager.load_channel_ids()
            if saved_channel_ids:
                self.selected_channel_ids = saved_channel_ids
                self.add_status_message(f"{len(saved_channel_ids)}개의 저장된 관심 채널이 로드되었습니다.")
        except Exception:
            pass
        
        # 저장된 컬럼 크기 불러오기
        saved_widths = self.settings.value('column_widths', [])
        if saved_widths and len(saved_widths) == self.results_table.columnCount():
            try:
                # 리스트 형태로 변환하여 안전하게 처리
                self.column_widths = [int(w) for w in saved_widths if isinstance(w, (int, float, str)) and str(w).isdigit()]
                if len(self.column_widths) == self.results_table.columnCount():
                    self.restore_column_widths()
            except (ValueError, TypeError):
                pass  # 오류 발생시 기본 크기 사용
    
    def reset_settings(self):
        self.keyword_input.clear()
        self.category_combo.setCurrentIndex(0)
        self.max_results_spin.setValue(10)
        self.days_range_spin.setValue(10)
        self.min_hourly_views_spin.setValue(600.0)
        self.min_views_spin.setValue(20000)
        self.region_combo.setCurrentIndex(0)
        self.language_combo.setCurrentIndex(0)
        self.show_channel_info_check.setChecked(False)
        
        self.add_status_message("설정이 초기화되었습니다.")
    
    def on_table_cell_clicked(self, row: int, column: int):
        """테이블 셀 클릭 이벤트 처리"""
        if column == 8:  # 영상링크 컬럼
            item = self.results_table.item(row, column)
            if item:
                url = item.data(Qt.UserRole)  # UserRole에서 실제 URL 가져오기
                if url and url.startswith('http'):
                    QDesktopServices.openUrl(QUrl(url))
                    self.add_status_message(f"영상을 브라우저에서 열었습니다")
        elif column == 9:  # 채널링크 컬럼
            item = self.results_table.item(row, column)
            if item:
                url = item.data(Qt.UserRole)  # UserRole에서 실제 URL 가져오기
                if url and url.startswith('http'):
                    QDesktopServices.openUrl(QUrl(url))
                    self.add_status_message(f"채널을 브라우저에서 열었습니다")
        elif column == 10:  # 스크립트 편집 컬럼
            item = self.results_table.item(row, column)
            if item:
                video_url = item.data(Qt.UserRole)
                if video_url and video_url.startswith('http'):
                    self.open_script_editor(video_url, row)
                    self.add_status_message(f"스크립트 편집 창을 열었습니다")

    def open_script_editor(self, video_url: str, row: int):
        """스크립트 편집 창 열기"""
        try:
            # 해당 행의 영상 정보 가져오기
            video_title = ""
            video_type = "롱폼"  # 기본값
            if row < len(self.results):
                video_title = self.results[row].get('title', '')
                duration_seconds = self.results[row].get('duration_seconds', 0)
                video_type = "쇼츠" if duration_seconds > 0 and duration_seconds <= 60 else "롱폼"

            # 스크립트 편집 다이얼로그 열기
            dialog = ScriptEditorDialog(video_url, video_title, video_type, self)
            dialog.show()  # 모달이 아닌 일반 창으로 열기

        except Exception as e:
            QMessageBox.critical(self, "오류", f"스크립트 편집 창을 여는 중 오류가 발생했습니다:\n{str(e)}")
    
    def save_column_widths(self):
        """현재 컬럼 너비 저장"""
        self.column_widths = []
        for i in range(self.results_table.columnCount()):
            self.column_widths.append(self.results_table.columnWidth(i))
    
    def restore_column_widths(self):
        """저장된 컬럼 너비 복원"""
        if hasattr(self, 'column_widths'):
            for i, width in enumerate(self.column_widths):
                if isinstance(width, (int, float)) and width > 0:
                    self.results_table.setColumnWidth(i, int(width))
    
    def sort_table_column(self, column: int):
        """컬럼별 커스텀 정렬"""
        if not hasattr(self, 'results') or not self.results:
            return
        
        # 현재 컬럼 크기 저장
        self.save_column_widths()
            
        # 현재 정렬 방향 확인
        current_order = getattr(self, f'_sort_order_{column}', Qt.AscendingOrder)
        new_order = Qt.DescendingOrder if current_order == Qt.AscendingOrder else Qt.AscendingOrder
        setattr(self, f'_sort_order_{column}', new_order)
        
        # 정렬 키 매핑
        sort_keys = {
            0: 'channel_name',
            1: 'title', 
            2: 'upload_date',
            3: 'view_count',
            4: 'hourly_views',
            5: 'subscriber_count',
            6: 'like_subscriber_ratio'
        }
        
        if column in sort_keys:
            sort_key = sort_keys[column]
            
            # 결과 데이터 정렬
            try:
                sorted_results = sorted(
                    self.results, 
                    key=lambda x: x.get(sort_key, 0) if isinstance(x.get(sort_key, 0), (int, float)) else 0,
                    reverse=(new_order == Qt.DescendingOrder)
                )
                
                # 테이블 업데이트
                self.results = sorted_results
                self.populate_table(sorted_results)
                
                # 컬럼 크기 복원
                self.restore_column_widths()
                
                self.add_status_message(f"{self.results_table.horizontalHeaderItem(column).text()} 컬럼으로 정렬됨")
                
            except Exception as e:
                self.add_status_message(f"정렬 오류: {str(e)}")
    
    def on_table_cell_entered(self, row: int, column: int):
        """마우스가 셀 위로 올라갔을 때 커서 변경 및 썸네일 표시"""
        if column in [8, 9, 10]:  # 링크 컬럼들 + 스크립트 편집 컬럼
            self.results_table.setCursor(QCursor(Qt.PointingHandCursor))

            # 영상링크 컬럼(8)에서 썸네일 표시
            if column == 8 and row < len(self.results):
                thumbnail_url = self.results[row].get('thumbnail_url', '')
                if thumbnail_url:
                    cursor_pos = QCursor.pos()
                    # 커서 오른쪽 아래에 툴팁 표시
                    tooltip_pos = cursor_pos
                    tooltip_pos.setX(tooltip_pos.x() + 20)
                    tooltip_pos.setY(tooltip_pos.y() + 20)
                    self.thumbnail_tooltip.show_thumbnail(thumbnail_url, tooltip_pos)
                    # 3초 후 자동 숨김
                    self.tooltip_timer.start(3000)
        else:
            self.results_table.setCursor(QCursor(Qt.ArrowCursor))
            self.hide_thumbnail_tooltip()
    
    def hide_thumbnail_tooltip(self):
        """썸네일 툴팁 숨기기"""
        self.thumbnail_tooltip.hide()
        self.tooltip_timer.stop()
    
    def eventFilter(self, obj, event):
        """이벤트 필터로 마우스 이벤트 처리"""
        if obj == self.results_table:
            if event.type() == event.Type.Leave:
                # 마우스가 테이블을 벗어나면 툴팁 숨기기
                self.hide_thumbnail_tooltip()
        return super().eventFilter(obj, event)
    
    def refresh_api_quota(self):
        """API 할당량 새로고침"""
        api_key = APIKeyManager.load_api_key()
        
        if not api_key:
            self.api_quota_label.setText("API 키 설정 필요")
            return
        
        try:
            analyzer = YouTubeAnalyzer(api_key)
            quota_info = analyzer.get_quota_usage()
            
            if quota_info['available']:
                if quota_info['status'] == 'active':
                    self.api_quota_label.setText("✅ API 사용 가능")
                    self.api_quota_label.setStyleSheet("QLabel { color: #2e7d32; font-size: 11px; }")
                else:
                    self.api_quota_label.setText(f"⚠️ 상태: {quota_info['status']}")
                    self.api_quota_label.setStyleSheet("QLabel { color: #f57c00; font-size: 11px; }")
            else:
                status = quota_info['status']
                if status == 'quota_exceeded':
                    self.api_quota_label.setText("❌ 할당량 초과")
                elif status == 'invalid_key':
                    self.api_quota_label.setText("❌ 잘못된 API 키")
                elif status == 'unauthorized':
                    self.api_quota_label.setText("❌ 인증 실패")
                elif status == 'permission_denied':
                    self.api_quota_label.setText("❌ 권한 없음")
                elif status == 'bad_request':
                    self.api_quota_label.setText("❌ 잘못된 요청")
                elif status == 'connection_error':
                    self.api_quota_label.setText("❌ 연결 오류")
                else:
                    self.api_quota_label.setText(f"❌ 오류: {status}")
                self.api_quota_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
                
        except Exception as e:
            self.api_quota_label.setText(f"❌ 확인 실패: {str(e)[:20]}...")
            self.api_quota_label.setStyleSheet("QLabel { color: #d32f2f; font-size: 11px; }")
    
    def show_subscriptions(self):
        """구독 채널 선택 다이얼로그 열기"""
        api_key = APIKeyManager.load_api_key()
        
        if not api_key:
            QMessageBox.warning(self, "경고", "먼저 YouTube API 키를 설정해주세요.")
            return
        
        try:
            # 구독 채널 선택 다이얼로그 열기
            dialog = SubscriptionDialog(self)
            
            if dialog.exec() == QDialog.Accepted:
                # 새로운 구독 채널 선택 시에만 업데이트
                new_selected_ids = dialog.get_selected_channel_ids()
                selected_count = len(new_selected_ids)
                
                if selected_count > 0:
                    # 구독 채널 ID만 업데이트하고 이전 검색 관련 ID는 유지하지 않음
                    self.selected_channel_ids = new_selected_ids[:]
                    self.add_status_message(f"{selected_count}개의 구독 채널이 선택되었습니다.")
                    # 채널 카테고리를 "구독채널"로 자동 설정
                    self.category_combo.setCurrentText("구독채널")
                else:
                    self.add_status_message("선택된 구독 채널이 없습니다.")
                    self.selected_channel_ids = []
            
        except Exception as e:
            QMessageBox.critical(self, "오류", f"구독 채널 설정 중 오류가 발생했습니다:\n{str(e)}")
            self.add_status_message(f"구독 채널 설정 오류: {str(e)}")

    def show_script_instructions(self):
        """스크립트 지침설정 다이얼로그 열기"""
        try:
            dialog = ScriptInstructionsDialog(self)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(self, "오류", f"스크립트 지침설정 중 오류가 발생했습니다:\n{str(e)}")

    def add_status_message(self, message: str):
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.status_text.append(f"[{timestamp}] {message}")

    def create_menu_bar(self):
        """메뉴바 생성"""
        menubar = self.menuBar()

        # 계정 메뉴
        account_menu = menubar.addMenu('계정')

        # 로그아웃 메뉴
        logout_action = account_menu.addAction('로그아웃')
        logout_action.triggered.connect(self.logout)

        # 관리자 메뉴 (숨겨진 단축키로 접근)
        admin_action = account_menu.addAction('관리자 패널')
        admin_action.setShortcut('Ctrl+Shift+A')
        admin_action.triggered.connect(self.open_admin_panel)

    def logout(self):
        """로그아웃"""
        reply = QMessageBox.question(
            self,
            "로그아웃",
            "정말 로그아웃하시겠습니까?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            from supabase_config import AuthManager
            auth_manager = AuthManager()
            if auth_manager.logout():
                QMessageBox.information(self, "로그아웃", "로그아웃되었습니다.")
                self.close()
                # 프로그램 재시작을 위해 새로운 인스턴스 실행
                QApplication.quit()
            else:
                QMessageBox.warning(self, "오류", "로그아웃 중 오류가 발생했습니다.")

    def open_admin_panel(self):
        """관리자 패널 열기"""
        from admin_panel import AdminLoginDialog, AdminPanel

        # 관리자 패스워드 확인
        admin_login = AdminLoginDialog(self)
        if admin_login.exec() == QDialog.Accepted:
            # 관리자 패널 열기
            admin_panel = AdminPanel(self)
            admin_panel.exec()

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("시돈띵의 YouTube Hot Finder")
    app.setOrganizationName("시돈띵")

    # 인증 체크
    from auth_dialog import AuthDialog
    from supabase_config import AuthManager

    auth_manager = AuthManager()

    # 초기 관리자 계정 생성 시도
    admin_result = auth_manager.create_admin_account()
    if not admin_result["success"]:
        print(f"관리자 계정 생성 실패: {admin_result['error']}")

    current_user = auth_manager.get_current_user()

    # 인증 체크 - 항상 로그인 다이얼로그 표시
    auth_dialog = AuthDialog()

    # 로그인 성공 시 실행될 윈도우를 미리 준비
    window = None

    def on_login_success(user_data):
        # 로그인 성공 후 메인 윈도우 표시
        nonlocal window
        window = YouTubeHotFinder()
        window.current_user = user_data
        window.show()

    auth_dialog.login_success.connect(on_login_success)

    # 로그인 다이얼로그 실행
    dialog_result = auth_dialog.exec()

    if dialog_result == QDialog.Accepted:
        # 로그인 성공한 경우 메인 루프 실행
        if window is not None:
            sys.exit(app.exec())
        else:
            # 윈도우가 생성되지 않았으면 프로그램 종료
            sys.exit(0)
    else:
        # 로그인 다이얼로그가 취소된 경우 프로그램 종료
        sys.exit(0)


if __name__ == "__main__":
    main()