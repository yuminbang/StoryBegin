import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
base_url = os.getenv("OPENAI_BASE_URL")
model_name = os.getenv("MODEL_NAME")

print(f"DEBUG: OPENAI_BASE_URL = '{base_url}'")
print(f"DEBUG: MODEL_NAME = '{model_name}'")

if not api_key:
    print("ERROR: OPENAI_API_KEY is missing")
    exit(1)

# Construct the full URL for chat completions
if base_url.endswith("/"):
    url = f"{base_url}chat/completions"
else:
    url = f"{base_url}/chat/completions"

print(f"DEBUG: Testing URL: {url}")

headers = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {api_key}"
}

data = {
    "model": model_name,
    "messages": [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"}
    ]
}

try:
    response = requests.post(url, headers=headers, json=data, timeout=10)
    print(f"DEBUG: Status Code: {response.status_code}")
    print(f"DEBUG: Response Body: {response.text}")
except Exception as e:
    print(f"ERROR: Request failed: {e}")
