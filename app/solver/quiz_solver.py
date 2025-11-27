# app/solver/quiz_solver.py

import asyncio
import httpx
from app.models import QuizRequest, SubmissionPayload, SubmissionResponse
from app.solver.browser import scrape_page_content_sync
from app.solver.llm_parser import parse_instructions_with_llm
from app.solver.data_processor import analyze_data


async def solve_quiz_task(task: QuizRequest):
    """
    Full quiz solving pipeline:
    """

    print(f"--- Starting Quiz Chain for {task.email} at {task.url} ---")

    try:
        # 1️⃣ Load HTML content (headless browser)
        page_content = await asyncio.to_thread(scrape_page_content_sync, str(task.url))
        if not page_content:
            print("CRITICAL: Failed to load page content.")
            return

        # 2️⃣ Use LLM to parse instructions
        instructions = parse_instructions_with_llm(page_content)
        if not instructions:
            print("CRITICAL: LLM failed to parse instructions.")
            return

        # 3️⃣ Process the task
        answer = await analyze_data(instructions, page_content)
        if answer is None:
            print("CRITICAL: Could not compute answer.")
            return

        # 4️⃣ Build submission JSON
        submission = SubmissionPayload(
            email=task.email,
            secret=task.secret,
            url=str(task.url),      # CONVERT HttpUrl → string
            answer=answer
        )

        submission_json = {
            "email": submission.email,
            "secret": submission.secret,
            "url": str(submission.url),
            "answer": submission.answer
        }

        submit_url = str(instructions.submission_url)
        print(f"Submitting answer to {submit_url}")

        # 5️⃣ Submit answer
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(submit_url, json=submission_json)

        response.raise_for_status()
        result = SubmissionResponse(**response.json())

        print(f"Submission: Correct={result.correct}, Reason={result.reason}")

        # 6️⃣ Continue if server gives next URL
        if result.url:
            next_task = task.copy(update={"url": str(result.url)})
            print(f"Proceeding to next quiz URL: {result.url}")
            await solve_quiz_task(next_task)

        else:
            print("--- QUIZ COMPLETE ---")

    except Exception as e:
        print(f"FATAL ERROR in solve_quiz_task: {e}")
