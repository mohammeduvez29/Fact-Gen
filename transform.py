# src/transform.py
import os
import json
import re
from dotenv import load_dotenv
from google import genai
import logging

load_dotenv()
logger = logging.getLogger("fake-news-llm.transform")
logger.setLevel(logging.INFO)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY missing in .env")

client = genai.Client(api_key=GEMINI_API_KEY)
MODEL_NAME = os.getenv("GEMINI_MODEL", "models/gemini-2.5-flash")

STRICT_JSON_INSTRUCTION = """
IMPORTANT: Output EXACTLY ONE JSON OBJECT and NOTHING ELSE (no explanation, no headings, no markdown).
The JSON MUST contain these keys:
- real_news: string  (a single clear, journalistic paragraph — 1-4 sentences)
- sources: array of strings (0-3 URLs or short citations)
- confidence: number between 0 and 1 (model's confidence in factuality)

Example (exact format):
{"real_news":"...","sources":["https://..."],"confidence":0.92}
"""

def _build_prompt(fake_text: str) -> str:
    return (
        "You are a professional journalist and fact-checker.\n\n"
        f"Input fake news:\n\"\"\"{fake_text}\"\"\"\n\n"
        "Task:\n"
        "1) Correct any false claims and present the corrected facts in a neutral, journalistic tone.\n"
        "2) Provide up to 3 trustworthy sources (URLs or short citation strings) that support the corrected facts.\n"
        "3) Be concise: real_news should be a single paragraph (1-4 sentences).\n\n"
        + STRICT_JSON_INSTRUCTION +
        "\nNow produce the JSON ONLY.\n"
    )

def _call_model(prompt: str) -> str:
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=[{"role": "user", "parts": [{"text": prompt}]}],
    )
    # preferred attribute
    text = getattr(response, "text", None) or getattr(response, "output_text", None) or str(response)
    # ensure it's a str
    return str(text)

def _extract_json_from_text(text: str):
    """Find first {...} JSON block and parse it, else None."""
    if not text:
        return None
    # Clean common wrappers
    candidate = text.strip().strip("` \n\t")
    # Try full-load
    try:
        return json.loads(candidate)
    except Exception:
        pass
    # Find first JSON object using braces matching heuristic
    first_open = candidate.find("{")
    last_close = candidate.rfind("}")
    if first_open != -1 and last_close != -1 and last_close > first_open:
        fragment = candidate[first_open:last_close+1]
        try:
            return json.loads(fragment)
        except Exception:
            # fallback: try to progressively shrink trailing chars until parse succeeds
            for cut in range(last_close, first_open, -1):
                fragment = candidate[first_open:cut+1]
                try:
                    return json.loads(fragment)
                except Exception:
                    continue
    return None

def _fallback_to_paragraph(text: str) -> str:
    """If model didn't return JSON, try to extract the 'Chosen Best Option' or collapse bullets into a paragraph."""
    if not text:
        return ""
    # If it explicitly contains "Chosen Best Option" capture following lines
    m = re.search(r"Chosen Best Option[:\-\s]*\n(.+)", text, flags=re.IGNORECASE | re.DOTALL)
    if m:
        chosen = m.group(1).strip()
        # Remove markdown '>' blockquote markers and headings and collapse into single paragraph
        cleaned = re.sub(r"^[>\*\-\s]+", "", chosen, flags=re.MULTILINE)
        cleaned = re.sub(r"\n+", " ", cleaned).strip()
        # remove markdown headings like **...**
        cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
        return cleaned
    # else remove bullets/numbering and join lines
    cleaned = re.sub(r"^[\-\*\d\.\)\s]+", "", text, flags=re.MULTILINE)
    cleaned = re.sub(r"\n+", " ", cleaned).strip()
    # If still long with options, try to pick first sentence
    sentences = re.split(r'(?<=[.!?])\s+', cleaned)
    if sentences:
        return sentences[0].strip()
    return cleaned

def transform(fake_text: str) -> dict:
    prompt = _build_prompt(fake_text)
    logger.info("Calling model %s ...", MODEL_NAME)
    raw = _call_model(prompt)
    logger.debug("Raw model output: %s", raw)

    parsed = _extract_json_from_text(raw)
    if parsed:
        # Normalize fields
        real = parsed.get("real_news") or parsed.get("text") or ""
        sources = parsed.get("sources") or []
        if isinstance(sources, str):
            sources = [sources]
        try:
            confidence = float(parsed.get("confidence", 0.0))
        except Exception:
            confidence = 0.0
        return {
            "real_news": real.strip(),
            "sources": sources,
            "metadata": {"model": MODEL_NAME, "confidence": confidence}
        }

    # Fallback path when JSON parse failed
    logger.warning("Model did not return parseable JSON. Falling back to text-cleaning.")
    paragraph = _fallback_to_paragraph(raw)
    return {
        "real_news": paragraph,
        "sources": [],
        "metadata": {"model": MODEL_NAME, "fallback": True, "raw_sample": raw[:400]}
    }
