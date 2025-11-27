import json
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import openai

from app.models import QuizInstructions
from app.security import OPENAI_API_KEY

BASE_URL = "https://tds-llm-analysis.s-anand.net"

# initialize LLM client
if OPENAI_API_KEY:
    client = openai.OpenAI(api_key=OPENAI_API_KEY)
else:
    client = None


SYSTEM_PROMPT = """
You extract quiz instructions from webpage text.

You MUST output strict JSON:

{
  "task_type": "scraping | data_analysis | visualization | audio | api | text | unknown",
  "question": "...",
  "submission_url": "...",
  "data_source_url": "..." 
}

Rules:
- If no question is present → question = "Extract the answer from the page"
- Never return null submission_url → default "/submit"
- If task_type is unknown or confusing → use "unknown"
- Do NOT invent file URLs.
- If URLs start with "/", return them as-is.
"""

def parse_instructions_with_llm(page_content: str) -> QuizInstructions | None:
    if not client:
        print("[llm_parser] ERROR: Missing API key")
        return None

    soup = BeautifulSoup(page_content, "html.parser")
    text = soup.get_text("\n", strip=True)

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text}
            ],
            response_format={"type": "json_object"}
        )

        raw = response.choices[0].message.content
        data = json.loads(raw)

        # ------------------ FIX MISSING QUESTION ------------------
        if not data.get("question"):
            data["question"] = "Extract the answer from the page"
            print("[llm_parser] Fixed missing question")

        # ---------------- FIX MISSING SUBMISSION URL --------------
        if not data.get("submission_url"):
            data["submission_url"] = "/submit"
            print("[llm_parser] Inserted default submission URL")

        # Convert relative → absolute
        if data["submission_url"].startswith("/"):
            fixed = urljoin(BASE_URL, data["submission_url"])
            print(f"[llm_parser] Fixed submission URL: {data['submission_url']} -> {fixed}")
            data["submission_url"] = fixed

        # ------------------ FIX MISSING DATA SOURCE ---------------
        if data.get("data_source_url") and data["data_source_url"].startswith("/"):
            fixed = urljoin(BASE_URL, data["data_source_url"])
            print(f"[llm_parser] Fixed data URL: {data['data_source_url']} -> {fixed}")
            data["data_source_url"] = fixed

        # ------------------ FIX INVALID TASK TYPES ----------------
        if data["task_type"] == "download":
            print("[llm_parser] task_type=download → converting to data_analysis")
            data["task_type"] = "data_analysis"

        allowed = [
            "scraping", "data_analysis", "visualization",
            "audio", "api", "text", "unknown"
        ]
        if data["task_type"] not in allowed:
            print(f"[llm_parser] Invalid task_type '{data['task_type']}' → changed to 'unknown'")
            data["task_type"] = "unknown"

        return QuizInstructions(**data)

    except Exception as e:
        print(f"[llm_parser] Error parsing instructions: {e}")
        print("[llm_parser] RAW OUTPUT:", locals().get("raw", "NONE"))
        return None
