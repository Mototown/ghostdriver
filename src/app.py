"""
app.py — FastAPI web interface for Ghost Driver.

Endpoints:
  POST /analyze     — Upload a telemetry CSV, get coaching feedback
  POST /followup    — Ask a follow-up question in the same session
  GET  /health      — Health check
  GET  /sample      — Download the sample telemetry CSV
"""

import os
import json
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

# Add src to path when running from project root
import sys
sys.path.insert(0, str(Path(__file__).parent))

from parser import load_telemetry, lap_summary
from analyzer import compute_lap_diff
from coach import get_coaching_feedback, get_followup_feedback

app = FastAPI(
    title="Ghost Driver",
    description="AI-powered racing coach — upload your telemetry, get coached by IBM Bob.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store (conversation history keyed by session_id)
# For production use a proper cache/DB
_sessions: dict[str, list] = {}

SAMPLE_CSV_PATH = Path(__file__).parent.parent / "data" / "sample_telemetry.csv"


class FollowUpRequest(BaseModel):
    session_id: str
    question: str


@app.get("/health")
def health():
    return {"status": "ok", "service": "ghost-driver"}


@app.get("/sample")
def get_sample():
    """Download the sample telemetry CSV to test the /analyze endpoint."""
    if not SAMPLE_CSV_PATH.exists():
        raise HTTPException(status_code=404, detail="Sample CSV not found.")
    return FileResponse(
        path=str(SAMPLE_CSV_PATH),
        media_type="text/csv",
        filename="sample_telemetry.csv",
    )


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    driver_name: Optional[str] = Form(default=None),
    session_id: Optional[str] = Form(default=None),
):
    """
    Upload a telemetry CSV and receive AI coaching feedback from IBM Bob.

    The CSV must have columns: lap, distance_m, speed_kmh, throttle_pct,
    brake_pct, gear, time_s

    'lap' values must be either 'driver' or 'reference'.

    Returns JSON with:
      - session_id (use for follow-up questions)
      - lap summaries for driver and reference
      - structured diff data
      - coaching feedback from IBM Bob (natural language)
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only CSV files are accepted.")

    # Save upload to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        driver_df, reference_df = load_telemetry(tmp_path)
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(status_code=422, detail=str(e))
    finally:
        os.unlink(tmp_path)

    driver_summary = lap_summary(driver_df, "driver")
    reference_summary = lap_summary(reference_df, "reference")
    diff = compute_lap_diff(driver_df, reference_df)

    try:
        feedback, history = get_coaching_feedback(diff, driver_name=driver_name)
    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"IBM Bob API error: {str(e)}")

    # Store session
    sid = session_id or f"session_{abs(hash(content))}"
    _sessions[sid] = history

    return JSONResponse({
        "session_id": sid,
        "driver_summary": driver_summary,
        "reference_summary": reference_summary,
        "diff": diff,
        "coaching_feedback": feedback,
    })


@app.post("/followup")
def followup(body: FollowUpRequest):
    """
    Ask a follow-up question about your lap analysis.
    Requires a valid session_id from a prior /analyze call.

    Example questions:
      - "What should I focus on in my next session?"
      - "Can you explain the braking zone issue in more detail?"
      - "How do I improve my throttle application mid-corner?"
    """
    history = _sessions.get(body.session_id)
    if not history:
        raise HTTPException(
            status_code=404,
            detail="Session not found. Run /analyze first to start a coaching session.",
        )

    try:
        feedback, updated_history = get_followup_feedback(body.question, history)
    except EnvironmentError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"IBM Bob API error: {str(e)}")

    _sessions[body.session_id] = updated_history

    return JSONResponse({"coaching_feedback": feedback})
