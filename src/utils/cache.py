"""Simple file-based cache for API responses"""
import json
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import logging


class CacheManager:
    """File-based cache for API responses with TTL support"""

    def __init__(self, cache_dir: Path, ttl_hours: int = 24):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = timedelta(hours=ttl_hours)
        self.logger = logging.getLogger(__name__)

    def _get_cache_key(self, prompt: str, aspect_ratio: str, provider: str) -> str:
        """Generate unique cache key from inputs"""
        content = f"{provider}:{prompt}:{aspect_ratio}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def get(self, prompt: str, aspect_ratio: str, provider: str) -> Optional[str]:
        """Retrieve cached file path if exists and not expired"""
        cache_key = self._get_cache_key(prompt, aspect_ratio, provider)
        cache_file = self.cache_dir / f"{cache_key}.json"

        if not cache_file.exists():
            self.logger.debug(f"Cache miss for key: {cache_key}")
            return None

        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)

            cached_time = datetime.fromisoformat(cache_data['timestamp'])
            if datetime.now() - cached_time < self.ttl:
                file_path = cache_data.get('file_path')
                if file_path and Path(file_path).exists():
                    self.logger.debug(f"Cache hit for key: {cache_key}")
                    return file_path
                else:
                    self.logger.debug(f"Cached file no longer exists: {file_path}")
                    # Clean up stale cache entry
                    cache_file.unlink(missing_ok=True)
            else:
                self.logger.debug(f"Cache expired for key: {cache_key}")
                cache_file.unlink(missing_ok=True)

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            self.logger.warning(f"Invalid cache file {cache_file}: {e}")
            cache_file.unlink(missing_ok=True)

        return None

    def set(self, prompt: str, aspect_ratio: str, provider: str, file_path: str):
        """Save file path to cache"""
        cache_key = self._get_cache_key(prompt, aspect_ratio, provider)
        cache_file = self.cache_dir / f"{cache_key}.json"

        cache_data = {
            'file_path': file_path,
            'timestamp': datetime.now().isoformat(),
            'prompt': prompt[:100],  # Truncate for readability
            'aspect_ratio': aspect_ratio,
            'provider': provider,
            'cache_key': cache_key
        }

        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=2)
            self.logger.debug(f"Cached result for key: {cache_key}")
        except Exception as e:
            self.logger.error(f"Failed to write cache file {cache_file}: {e}")

    def clear_expired(self):
        """Remove all expired cache entries"""
        removed_count = 0
        for cache_file in self.cache_dir.glob("*.json"):
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache_data = json.load(f)

                cached_time = datetime.fromisoformat(cache_data['timestamp'])
                if datetime.now() - cached_time >= self.ttl:
                    cache_file.unlink()
                    removed_count += 1

            except Exception as e:
                self.logger.warning(f"Error checking cache file {cache_file}: {e}")
                cache_file.unlink(missing_ok=True)
                removed_count += 1

        if removed_count > 0:
            self.logger.info(f"Removed {removed_count} expired cache entries")

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        cache_files = list(self.cache_dir.glob("*.json"))
        total_count = len(cache_files)

        valid_count = 0
        expired_count = 0

        for cache_file in cache_files:
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    cache_data = json.load(f)

                cached_time = datetime.fromisoformat(cache_data['timestamp'])
                if datetime.now() - cached_time < self.ttl:
                    valid_count += 1
                else:
                    expired_count += 1

            except Exception:
                expired_count += 1

        return {
            'total_entries': total_count,
            'valid_entries': valid_count,
            'expired_entries': expired_count,
            'cache_dir': str(self.cache_dir),
            'ttl_hours': self.ttl.total_seconds() / 3600
        }