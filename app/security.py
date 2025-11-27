import os
from dotenv import load_dotenv

# Load environment variables from a .env file
load_dotenv()

# Retrieve secrets from environment variables
APP_SECRET = os.getenv("APP_SECRET")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# ---- START OF DEBUGGING CODE ----
# This will print the loaded secret when the application starts.
# Watch for this in your uvicorn terminal when you save the file.
print("--- DEBUGGING ---")
print(f"Loaded APP_SECRET from .env: '{APP_SECRET}'")
print("--- END DEBUGGING ---")
# ---- END OF DEBUGGING CODE ----


def verify_secret(secret: str) -> bool:
    """
    Verifies the provided secret against the application's secret.
    """
    # ---- START OF DEBUGGING CODE ----
    # This will print every time the /solve_quiz endpoint is called.
    print("--- VERIFYING SECRET ---")
    print(f"Received secret from API call: '{secret}'")
    print(f"Comparing with loaded APP_SECRET: '{APP_SECRET}'")
    
    is_match = secret == APP_SECRET
    print(f"Do they match? -> {is_match}")
    print("--- END VERIFICATION ---")
    # ---- END OF DEBUGGING CODE ----

    if not APP_SECRET or not secret:
        return False
    
    return is_match


load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
APP_SECRET = os.getenv("APP_SECRET")

DEEPGRAM_API_KEY = os.getenv("Deepgram_API_KEY")
