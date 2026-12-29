import os
import requests
from pathlib import Path
from database import PodcastDatabase
from audio_validator import AudioValidator
from feed_auth import basic_auth_for_url
import config

class Downloader:
    def __init__(self, database: PodcastDatabase, download_manager=None):
        self.db = database
        self.download_manager = download_manager
        self.validator = AudioValidator()
        self.ensure_downloads_dir()
    
    def ensure_downloads_dir(self):
        Path(config.DOWNLOADS_DIR).mkdir(parents=True, exist_ok=True)
    
    def download_episode(self, episode_id: int) -> str:
        episode = self.db.get_episode(episode_id)
        if not episode:
            raise ValueError(f"Episode {episode_id} not found")
        
        if episode['downloaded'] and episode['local_path'] and os.path.exists(episode['local_path']):
            print(f"Episode {episode_id} already downloaded")
            return episode['local_path']
        
        print(f"Downloading episode {episode_id}: {episode['title']}")
        
        self.db.mark_episode_downloading(episode_id)
        
        feed_dir = os.path.join(config.DOWNLOADS_DIR, str(episode['feed_id']))
        os.makedirs(feed_dir, exist_ok=True)
        
        ext = Path(episode['original_url']).suffix or '.mp3'
        if '?' in ext:
            ext = ext.split('?')[0]
        
        filename = f"{episode_id}_{int(os.times().elapsed * 1000)}{ext}"
        local_path = os.path.join(feed_dir, filename)
        
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (compatible; ferorss/1.0)'
            }
            feed = self.db.get_feed(episode['feed_id'], include_credentials=True)
            auth = basic_auth_for_url(
                feed['original_url'],
                feed.get('auth_username'),
                feed.get('auth_password'),
                target_url=episode['original_url'],
            ) if feed else None
            response = requests.get(episode['original_url'], stream=True, timeout=60, verify=False, headers=headers, auth=auth)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            content_type = response.headers.get('content-type', '')
            
            ct_valid, ct_msg = self.validator.validate_content_type(content_type)
            if not ct_valid:
                raise ValueError(f"Content validation failed: {ct_msg}")
            
            if total_size > 0:
                size_valid, size_msg = self.validator.validate_file_size(total_size)
                if not size_valid:
                    raise ValueError(f"File size validation failed: {size_msg}")
            
            if self.download_manager and total_size > 0:
                self.download_manager.start_download(episode_id, total_size)
            
            downloaded = 0
            first_chunk = None
            with open(local_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        if first_chunk is None:
                            first_chunk = chunk
                            magic_valid, magic_msg = self.validator.validate_magic_bytes(chunk)
                            if not magic_valid:
                                raise ValueError(f"Audio validation failed: {magic_msg}")
                        
                        f.write(chunk)
                        downloaded += len(chunk)
                        if self.download_manager:
                            self.download_manager.update_progress(episode_id, downloaded)
            
            file_size = os.path.getsize(local_path)
            
            file_valid, file_msg = self.validator.validate_downloaded_file(local_path)
            if not file_valid:
                if os.path.exists(local_path):
                    os.remove(local_path)
                raise ValueError(f"Downloaded file validation failed: {file_msg}")
            
            print(f"File validation passed: {file_msg}")
            self.db.mark_episode_downloaded(episode_id, local_path, file_size)
            
            if self.download_manager:
                self.download_manager.finish_download(episode_id)
            
            print(f"Downloaded episode {episode_id} to {local_path}")
            return local_path
        
        except Exception as e:
            if os.path.exists(local_path):
                os.remove(local_path)
            self.db.mark_episode_download_failed(episode_id)
            print(f"Error downloading episode {episode_id}: {str(e)}")
            raise
    
    def get_episode_file(self, episode_id: int) -> str:
        episode = self.db.get_episode(episode_id)
        if not episode:
            raise ValueError(f"Episode {episode_id} not found")
        
        if episode['downloaded'] and episode['local_path'] and os.path.exists(episode['local_path']):
            return episode['local_path']
        
        if config.DOWNLOAD_ON_DEMAND:
            return self.download_episode(episode_id)
        
        raise ValueError(f"Episode {episode_id} not downloaded and on-demand downloading is disabled")
