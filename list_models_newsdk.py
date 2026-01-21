# src/list_models_newsdk.py
import os
from dotenv import load_dotenv

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set in .env")

from google import genai
client = genai.Client(api_key=GEMINI_API_KEY)

print("Listing models available to your API key (this may be long):\n")
models = client.list_models()
# print simple info
for m in models:
    # model object may have name, id, display_name
    name = getattr(m, "name", None) or getattr(m, "id", None) or str(m)
    display = getattr(m, "display_name", None) or getattr(m, "description", None)
    print(f"- {name}  (display: {display})")
