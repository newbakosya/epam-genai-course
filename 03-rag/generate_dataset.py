"""Generate the QA knowledge base: one Markdown note per topic from topics.json."""
import json
import time
from pathlib import Path

from openai import APIError

from llm_client import LLMClient

TOPICS_FILE = Path("topics.json")
DATA_DIR = Path("data")

SYSTEM_PROMPT = (
    "You are a senior QA engineer who writes short, practical study notes for testers. "
    "Write in clear, simple English. No marketing language, no emoji."
)

NOTE_PROMPT = """Write a study note on the topic: "{title}".
Requirements:
- 250-400 words, Markdown.
- Start with the heading "# {title}".
- Then these sections exactly: "## Summary" (2-3 sentences), "## Key points" (4-6 bullets),
  "## Example" (one concrete example from web, mobile, API or payment testing), "## Common mistakes" (3 bullets).
- Use real-looking values in examples (status codes, field names, amounts).
- Return only the Markdown note, without code fences."""


def front_matter(topic: dict, model: str) -> str:
    tags = ", ".join(topic["tags"])
    return (
        "---\n"
        f"id: {topic['id']}\n"
        f"title: {topic['title']}\n"
        f"category: {topic['category']}\n"
        f"tags: [{tags}]\n"
        f"level: {topic['level']}\n"
        f"source: generated with {model}, reviewed by Bauyrzhan Maksutov\n"
        "---\n\n"
    )


def clean(text: str) -> str:
    # Models sometimes wrap Markdown in ``` fences even when asked not to.
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
        text = text.rsplit("```", 1)[0]
    return text.strip() + "\n"


def generate_note(llm: LLMClient, title: str, attempts: int = 3) -> str:
    for attempt in range(1, attempts + 1):
        try:
            return llm.chat(SYSTEM_PROMPT, NOTE_PROMPT.format(title=title), temperature=0.4)
        except APIError as error:
            wait = 20 * attempt
            print(f"  error: {error.__class__.__name__}, retry in {wait}s")
            time.sleep(wait)
    raise RuntimeError(f"Could not generate note: {title}")


def main():
    DATA_DIR.mkdir(exist_ok=True)
    topics = json.loads(TOPICS_FILE.read_text(encoding="utf-8"))
    llm = LLMClient()

    for topic in topics:
        path = DATA_DIR / f"{topic['id']}.md"
        if path.exists():
            print(f"skip {path.name} (already exists)")
            continue
        print(f"generating {path.name}: {topic['title']}")
        body = clean(generate_note(llm, topic["title"]))
        path.write_text(front_matter(topic, llm.model) + body, encoding="utf-8")
        time.sleep(4)  # stay under the free-tier requests-per-minute limit

    print(f"done: {len(list(DATA_DIR.glob('*.md')))} notes in {DATA_DIR}/")


if __name__ == "__main__":
    main()