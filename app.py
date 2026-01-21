# src/app.py
import os
import logging
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

# import transform function from local module
# in src/app.py — replace existing import for transform with this
# robust import for transform (works when running as package or standalone)
# robust import for transform (works when running as package or standalone)
try:
    # when launching as a package: uvicorn src.app:app
    from .transform import transform
except Exception:
    # fallback when running differently or PYTHONPATH differs
    from transform import transform



logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fake-news-llm")

app = FastAPI(title="Fake→Real News Transformer", version="0.1")

# CORS (allow local dev origins)
_allowed = os.getenv("FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:5500,http://127.0.0.1:8000")
origins = [o.strip() for o in _allowed.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files and templates (paths relative to project root)
static_dir = os.path.join(os.path.dirname(__file__), "static")
templates_dir = os.path.join(os.path.dirname(__file__), "templates")

# If directory paths don't exist, log and continue (so we can debug)
if not os.path.isdir(static_dir):
    logger.warning("Static directory not found: %s", static_dir)
if not os.path.isdir(templates_dir):
    logger.warning("Templates directory not found: %s", templates_dir)

app.mount("/static", StaticFiles(directory=static_dir), name="static")
templates = Jinja2Templates(directory=templates_dir)


@app.get("/")
async def home(request: Request):
    # Render index.html from templates directory
    try:
        return templates.TemplateResponse("index.html", {"request": request})
    except Exception as e:
        logger.exception("Error rendering index.html")
        # return a helpful message instead of plain 404
        raise HTTPException(status_code=500, detail=f"Unable to render index.html: {str(e)}")


# simple health endpoint
@app.get("/health")
async def health():
    return {"status": "ok"}


# API input model
class NewsItem(BaseModel):
    text: str = Field(..., min_length=1)


@app.post("/transform")
async def transform_fake_news(item: NewsItem):
    # call the synchronous transform in a threadpool
    try:
        result = await run_in_threadpool(transform, item.text)
    except Exception as e:
        logger.exception("Error while transforming text")
        raise HTTPException(status_code=500, detail=f"Transformation failed: {str(e)}")

    # Normalize response
    if isinstance(result, dict):
        return {
            "real_news": result.get("real_news") or result.get("text") or "",
            "sources": result.get("sources", []),
            "metadata": result.get("metadata", {}),
        }
    return {"real_news": str(result), "sources": [], "metadata": {}}
