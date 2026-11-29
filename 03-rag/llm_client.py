"""LLM client for any OpenAI-compatible API (Google Gemini by default)."""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


class LLMClient:
    def __init__(self):
        self.model = os.getenv("LLM_MODEL", "gemini-3.5-flash")
        self.client = OpenAI(
            base_url=os.getenv("LLM_BASE_URL"),
            api_key=os.getenv("LLM_API_KEY"),
        )

    def chat(self, system_prompt: str, user_prompt: str, temperature: float = 0.2) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        return response.choices[0].message.content


if __name__ == "__main__":
    llm = LLMClient()
    print(llm.chat("You are a helpful assistant.", "Say hello in one short sentence."))
