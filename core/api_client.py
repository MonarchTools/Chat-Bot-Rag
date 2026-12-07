"""
API Client - Connects to GapGPT using settings from config.py.
"""
import logging
from openai import OpenAI
from config import API_KEY, BASE_URL, MODEL

logger = logging.getLogger("gapgpt.api")

class GapGPTClient:
    def __init__(self):
        if not API_KEY:
            raise ValueError("API Key در فایل config.py تنظیم نشده است.")
        if not MODEL:
            raise ValueError("نام مدل در فایل config.py تنظیم نشده است.")
            
        self.client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=60,
            max_retries=1
        )
        self.model = MODEL
        logger.info(f"GapGPT Client initialized with model: {MODEL}")

    def test_connection(self):
        logger.info("Testing API connection...")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": "فقط بنویس: اتصال برقرار است"
                }
            ],
            max_tokens=30
        )
        logger.info("API connection successful.")
        return response.choices[0].message.content

    def send_message(self, messages):
        logger.info("Sending request to GapGPT...")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.2
        )
        answer = response.choices[0].message.content
        logger.info("Response received successfully.")
        return answer or ""