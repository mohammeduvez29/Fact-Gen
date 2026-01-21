# test_model_api.py
import requests, os
from dotenv import load_dotenv
load_dotenv()

HOST = os.getenv("HOST", "127.0.0.1")
PORT = os.getenv("PORT", "8000")
URL = f"http://{HOST}:{PORT}/transform"

examples = [
    "Aliens invaded the White House and kidnapped the president!",
    "Millions of people fainted after drinking Coca-Cola mixed with Mentos.",
    "Donald Trump secretly controls the weather satellite system."
]

for e in examples:
    r = requests.post(URL, json={"text": e})
    print("INPUT:", e)
    print("RESPONSE:", r.json())
    print("---")
