import requests
import json

print("--- Starting API Test Script ---")

# --- IMPORTANT: EDIT THESE VALUES ---
your_email = "23f3000897@ds.study.iitm.ac.in"
your_secret = "jyoti_quiz_solver_2025"  # Use the exact secret from your .env file
# ------------------------------------

api_url = "http://127.0.0.1:8000/solve_quiz"

test_payload = {
  "email": your_email,
  "secret": your_secret,
  "url": "https://tds-llm-analysis.s-anand.net/demo"
}

print(f"Sending POST request to: {api_url}")
print(f"Payload being sent: {json.dumps(test_payload, indent=2)}")

try:
    response = requests.post(api_url, json=test_payload)
    
    print("\n--- Response Received ---")
    print(f"Status Code: {response.status_code}")
    print(f"Response JSON: {response.json()}")
    print("------------------------")

except requests.exceptions.ConnectionError as e:
    print("\n--- CONNECTION FAILED ---")
    print("Could not connect to the server. Is the uvicorn server running?")
    print(f"Error details: {e}")
    print("-------------------------")