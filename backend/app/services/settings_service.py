import json
import os
from typing import Dict, Any

SETTINGS_FILE = "backend/data/settings.json"

class SettingsService:
    def __init__(self):
        self._ensure_file_exists()
        self.settings = self._load_settings()

    def _ensure_file_exists(self):
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        if not os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'w') as f:
                json.dump({}, f)

    def _load_settings(self) -> Dict[str, Any]:
        try:
            with open(SETTINGS_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading settings: {e}")
            return {}

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self.settings.get(key, default)

    def set_setting(self, key: str, value: Any):
        self.settings[key] = value
        self._save_settings()

    def _save_settings(self):
        try:
            with open(SETTINGS_FILE, 'w') as f:
                json.dump(self.settings, f, indent=4)
        except Exception as e:
            print(f"Error saving settings: {e}")

settings_service = SettingsService()
