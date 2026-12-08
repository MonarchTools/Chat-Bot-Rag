"""
API Client - Reads settings from settings.json (managed via UI).
"""
import json
import logging
from pathlib import Path
from openai import OpenAI
from config import SETTINGS_FILE, DEFAULT_API_SETTINGS

logger = logging.getLogger("gapgpt.api")


class GapGPTClient:
    def __init__(self):
        settings = self._load_settings()
        
        self.api_key = settings.get("api_key", "")
        self.base_url = settings.get("base_url", DEFAULT_API_SETTINGS["base_url"])
        self.model = settings.get("model", DEFAULT_API_SETTINGS["model"])
        
        if not self.api_key:
            logger.warning("API Key not set. Please configure it in Settings page.")
            self.client = None
        else:
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=60,
                max_retries=1
            )
        logger.info(f"GapGPT Client initialized with model: {self.model}")

    def _load_settings(self) -> dict:
        if SETTINGS_FILE.exists():
            try:
                return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"Could not load settings.json: {e}")
        return DEFAULT_API_SETTINGS.copy()

    def reload(self):
        """Reload settings and recreate client."""
        settings = self._load_settings()
        self.api_key = settings.get("api_key", "")
        self.base_url = settings.get("base_url", DEFAULT_API_SETTINGS["base_url"])
        self.model = settings.get("model", DEFAULT_API_SETTINGS["model"])
        
        if not self.api_key:
            self.client = None
        else:
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=60,
                max_retries=1
            )
        logger.info(f"API client reloaded with model: {self.model}")

    def test_connection(self):
        if not self.client:
            raise ValueError("API Key is not configured. Please set it in Settings.")
        logger.info("Testing API connection...")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": "فقط بنویس: اتصال برقرار است"}],
            max_tokens=30
        )
        logger.info("API connection successful.")
        return response.choices[0].message.content

    def send_message(self, messages):
        if not self.client:
            raise ValueError("API Key is not configured. Please set it in Settings.")
        logger.info("Sending request to GapGPT...")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.2
        )
        answer = response.choices[0].message.content
        logger.info("Response received successfully.")
        return answer or ""