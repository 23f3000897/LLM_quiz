from pydantic import BaseModel, EmailStr, HttpUrl
from typing import Any, Literal, Optional, Union

class QuizRequest(BaseModel):
    """
    Defines the structure of the incoming POST request for a quiz task.
    """
    email: EmailStr
    secret: str
    url: HttpUrl

class SubmissionPayload(BaseModel):
    """
    Defines the structure for submitting an answer.
    """
    email: EmailStr
    secret: str
    url: Union[HttpUrl, str]   # URLs from instructions may be relative
    answer: Any

class SubmissionResponse(BaseModel):
    """
    Defines the structure of the response received after submitting an answer.
    """
    correct: bool
    url: Union[HttpUrl, str, None] = None
    reason: Optional[str] = None

class QuizInstructions(BaseModel):
    """
    A structured representation of the instructions parsed from a quiz page.
    """
    task_type: Literal[
        "data_analysis",
        "visualization",
        "scraping",
        "api",
        "text",
        "unknown",
        "download",
        "audio",
        "api",
    ]
    question: str
    data_source_url: Optional[Union[HttpUrl, str]] = None
    submission_url: Union[HttpUrl, str]   # <-- allow "/submit"
