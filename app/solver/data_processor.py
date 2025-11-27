import os
import json
import base64
import httpx
import pandas as pd
import tabula
import matplotlib.pyplot as plt
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from typing import Any

from app.models import QuizInstructions
from app.security import OPENAI_API_KEY

# ----------------------- LLM CLIENT -----------------------
import openai

llm_client = openai.OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

# ----------------------- DEEPGRAM v5 -----------------------
try:
    from deepgram import Deepgram

    DG_API_KEY = os.getenv("DEEPGRAM_API_KEY")
    dg = Deepgram(api_key=DG_API_KEY) if DG_API_KEY else None
except Exception as e:
    print("[ERROR] Deepgram init failed:", e)
    print("[WARNING] Deepgram SDK not installed or unusable.")
    dg = None


# =====================================================================
#                         HELPER: DOWNLOAD
# =====================================================================
async def download_file(url: str, folder="temp_data") -> str | None:
    os.makedirs(folder, exist_ok=True)
    filename = url.split("/")[-1] or "downloaded_file"
    local_path = os.path.join(folder, filename)

    print(f"[download] Fetching {url} → {local_path}")

    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=40) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        with open(local_path, "wb") as f:
            f.write(resp.content)

        print("[download] Done.")
        return local_path

    except Exception as e:
        print("[download] ERROR:", e)
        return None


# =====================================================================
#                        DATA ANALYSIS: CSV
# =====================================================================
def process_csv(path: str) -> Any:
    print(f"[analysis] Processing CSV: {path}")
    try:
        df = pd.read_csv(path)

        if "value" in df.columns:
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            s = df["value"].sum()
            return round(float(s), 4)

        return {"rows": len(df)}

    except Exception as e:
        print("[analysis] CSV error:", e)
        return None


# =====================================================================
#                        DATA ANALYSIS: PDF
# =====================================================================
def process_pdf(path: str) -> Any:
    print(f"[analysis] Processing PDF: {path}")
    try:
        tables = tabula.read_pdf(path, pages="all", multiple_tables=True)
        if not tables:
            return None

        df = tables[0]
        if "value" in df.columns:
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            s = df["value"].sum()
            return round(float(s), 4)

        return {"rows": len(df)}

    except Exception as e:
        print("[analysis] PDF error:", e)
        return None


# =====================================================================
#                     VISUALIZATION → base64 PNG
# =====================================================================
def process_visualization(path: str) -> str | None:
    print(f"[viz] Plotting: {path}")
    try:
        df = pd.read_csv(path)

        if "category" not in df.columns or "value" not in df.columns:
            return None

        plt.figure(figsize=(10, 6))
        plt.bar(df["category"], df["value"])
        plt.xticks(rotation=45)
        plt.tight_layout()

        out = "temp_data/chart.png"
        plt.savefig(out)
        plt.close()

        with open(out, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()

        return f"data:image/png;base64,{b64}"

    except Exception as e:
        print("[viz] ERROR:", e)
        return None


# =====================================================================
#                         SCRAPING (LLM)
# =====================================================================
def process_scraping(page_text: str, question: str) -> Any:
    if not llm_client:
        return None

    print("[scrape] Extracting answer using LLM")

    try:
        resp = llm_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Answer the question using ONLY the text given."},
                {"role": "user", "content": f"Text:\n{page_text}\n\nQuestion: {question}"}
            ]
        )
        ans = resp.choices[0].message.content.strip()

        # Try convert to number
        try:
            return int(ans)
        except:
            try:
                return float(ans)
            except:
                return ans

    except Exception as e:
        print("[scrape] LLM error:", e)
        return None


# =====================================================================
#                   AUDIO TASK (Deepgram v5)
# =====================================================================
def extract_audio_url(page_content: str, base_url: str) -> str | None:
    soup = BeautifulSoup(page_content, "html.parser")

    # find audio tags
    audio_tag = soup.find("audio")
    if audio_tag and audio_tag.get("src"):
        return urljoin(base_url, audio_tag.get("src"))

    # find .mp3/.opus links
    for a in soup.find_all("a"):
        href = a.get("href", "")
        if any(href.endswith(ext) for ext in [".mp3", ".wav", ".opus", ".m4a"]):
            return urljoin(base_url, href)

    return None


async def process_audio(page_content: str, base_url: str, instructions: QuizInstructions):
    if not dg:
        print("[audio] Deepgram disabled.")
        return None

    print("[audio] Extracting audio URL...")
    audio_url = extract_audio_url(page_content, base_url)

    if not audio_url:
        print("[audio] No audio file found.")
        return None

    print("[audio] Audio URL:", audio_url)

    audio_path = await download_file(audio_url, "audio_files")
    if not audio_path:
        return None

    print("[audio] Transcribing...")

    try:
       with open(audio_path, "rb") as f:
        buffer = f.read()

        response = await dg.transcription.prerecorded(
          buffer,
          {
            "model": "nova-2",
            "smart_format": True,
            "punctuate": True
          }
        )

        transcript = response["results"]["channels"][0]["alternatives"][0]["transcript"]
        print("[audio] Transcript:", transcript)

    except Exception as e:
     print("[audio] ERROR:", e)
     return None


    print("[audio] Asking LLM to answer question...")

    try:
        resp = llm_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Answer the question *only*."},
                {
                    "role": "user",
                    "content": f"Transcript:\n{transcript}\n\nQuestion:\n{instructions.question}"
                },
            ],
        )
        return resp.choices[0].message.content.strip()

    except Exception as e:
        print("[audio] LLM QA ERROR:", e)
        return None


# =====================================================================
#                             API TASK
# =====================================================================
async def process_api(url: str, question: str) -> Any:
    print("[api] Calling API:", url)

    try:
        async with httpx.AsyncClient() as client:
            r = await client.get(url)
            r.raise_for_status()
            data = r.json()

        if not llm_client:
            return data

        # Ask LLM to compute the answer
        resp = llm_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Answer based on the JSON provided."},
                {"role": "user", "content": f"JSON:\n{json.dumps(data)}\n\nQuestion:\n{question}"}
            ]
        )

        return resp.choices[0].message.content.strip()

    except Exception as e:
        print("[api] ERROR:", e)
        return None


# =====================================================================
#                          MASTER ROUTER
# =====================================================================
async def analyze_data(instr: QuizInstructions, page_content: str) -> Any:
    print(f"[data_processor] analyze_data() task={instr.task_type} src={instr.data_source_url}")

    soup = BeautifulSoup(page_content, "html.parser")
    text = soup.get_text("\n", strip=True)

    # ------------------ scraping -------------------
    if instr.task_type == "scraping":
        return process_scraping(text, instr.question)

    # ------------------ data analysis ----------------
    if instr.task_type == "data_analysis":
        if not instr.data_source_url:
            print("[data_analysis] Missing data source URL")
            return None

        file_path = await download_file(instr.data_source_url)

        if file_path.endswith(".csv"):
            return process_csv(file_path)

        if file_path.endswith(".pdf"):
            return process_pdf(file_path)

        print(f"[analysis] Unsupported file type: {file_path}")
        return None

    # ------------------ visualization ----------------
    if instr.task_type == "visualization":
        if not instr.data_source_url:
            print("[viz] Missing data source URL")
            return None

        file_path = await download_file(instr.data_source_url)
        return process_visualization(file_path)

    # ------------------ audio ------------------------
    if instr.task_type == "audio":
        return await process_audio(page_content, instr.submission_url, instr)

    # ------------------ api --------------------------
    if instr.task_type == "api":
        if not instr.data_source_url:
            print("[api] Missing data source URL")
            return None
        return await process_api(instr.data_source_url, instr.question)

    # ------------------ text-only --------------------
    if instr.task_type == "text":
        return process_scraping(text, instr.question)

    # ------------------ unknown → fallback ----------------
    print("[unknown] Trying audio scan...")
    audio_guess = extract_audio_url(page_content, instr.submission_url)
    if audio_guess:
        print("[unknown] Switching to AUDIO")
        return await process_audio(page_content, instr.submission_url, instr)

    print("[unknown] Falling to SCRAPING MODE")
    return process_scraping(text, instr.question)
