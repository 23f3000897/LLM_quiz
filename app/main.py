import os
from fastapi import FastAPI, BackgroundTasks, HTTPException, Request
from contextlib import asynccontextmanager
from app.models import QuizRequest
from app.security import verify_secret, APP_SECRET, OPENAI_API_KEY
from app.solver.quiz_solver import solve_quiz_task
from openai import OpenAI

client= OpenAI(api_key="OPENAI_API_KEY")

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up application...")
    if not APP_SECRET:
        raise RuntimeError("FATAL: APP_SECRET environment variable not set.")
    if not OPENAI_API_KEY:
        raise RuntimeError("FATAL: OPENAI_API_KEY not set.")
    print("Environment variables verified.")
    yield
    print("Shutting down application...")

app = FastAPI(lifespan=lifespan)

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Welcome to the Quiz Solver API!"}

@app.post("/solve_quiz")
async def solve_quiz_endpoint(request: Request, background_tasks: BackgroundTasks):
    try:
        payload = await request.json()
        task = QuizRequest(**payload)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or malformed JSON payload.")

    if not verify_secret(task.secret):
        raise HTTPException(status_code=403, detail="Forbidden: Invalid secret.")

    background_tasks.add_task(solve_quiz_task, task)

    return {
        "status": "accepted",
        "message": "Quiz solving task has been initiated in the background."
    }