"""
Prompt Manager - Builds system prompts for RAG and plain chat.
"""
from config import SYSTEM_PROMPT, RAG_SYSTEM_PROMPT


class PromptManager:
    def __init__(self):
        self.system_prompt = SYSTEM_PROMPT
        self.rag_system_prompt = RAG_SYSTEM_PROMPT

    def get_system_prompt(self):
        return self.system_prompt

    def get_rag_prompt(self, context):
        prompt = self.rag_system_prompt.format(context=context)
        prompt += (
            "\n\n⚠️ مهم: اگر اطلاعات کافی در اسناد بالا نیست، "
            "فقط بگو «نمی‌دانم» و از خودت پاسخ نساز."
        )
        return prompt

    def build_messages(self, user_message, history, context=""):
        messages = []

        if context:
            messages.append({"role": "system", "content": self.get_rag_prompt(context)})
        else:
            messages.append({"role": "system", "content": self.system_prompt})

        # فقط پیام‌های قبلی بدون system تکراری
        messages.extend([m for m in history[-20:] if m["role"] != "system"])
        messages.append({"role": "user", "content": user_message})
        return messages