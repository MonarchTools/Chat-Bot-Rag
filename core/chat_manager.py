
from config import SYSTEM_PROMPT


class ChatManager:

    def __init__(self):
        self.history = []

    def build_messages(self, user_message):

        return [
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            *self.history[-20:],
            {
                "role": "user",
                "content": user_message
            }
        ]

    def save_exchange(self, question, answer):

        self.history.extend([
            {
                "role": "user",
                "content": question
            },
            {
                "role": "assistant",
                "content": answer
            }
        ])

    def clear(self):
        self.history.clear()
