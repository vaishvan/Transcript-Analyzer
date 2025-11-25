from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
import sys
import os

# Add parent directory to path for imports
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)

from scoring_engine.scorer import TranscriptScorer

app = FastAPI(title="Transcript Grading API", version="1.0.0")

# Enable CORS for Streamlit frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with your Streamlit app URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global scorer instance
scorer = None


class TranscriptRequest(BaseModel):
    transcript: str


@app.on_event("startup")
async def startup_event():
    """Load rubric and preload model on startup."""
    global scorer
    
    # Look for Excel rubric first, then JSON
    data_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data"
    )
    
    # Check for Excel file
    excel_files = [f for f in os.listdir(data_dir) if f.endswith(('.xlsx', '.xls'))]
    json_files = [f for f in os.listdir(data_dir) if f.endswith('.json')]
    
    if excel_files:
        rubric_path = os.path.join(data_dir, excel_files[0])
        print(f"Loading Excel rubric from: {rubric_path}")
    elif json_files:
        rubric_path = os.path.join(data_dir, json_files[0])
        print(f"Loading JSON rubric from: {rubric_path}")
    else:
        raise FileNotFoundError("No rubric file (.xlsx or .json) found in data/ folder")
    
    print("Preloading sentence transformer model...")
    scorer = TranscriptScorer(rubric_path)
    print("✓ Scoring engine initialized successfully")


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "running",
        "service": "Transcript Grading API",
        "version": "1.0.0"
    }


@app.post("/score")
async def score_transcript(request: TranscriptRequest):
    """Score a transcript against the rubric."""
    if not request.transcript or not request.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")
    
    if scorer is None:
        raise HTTPException(status_code=503, detail="Scoring engine not initialized")
    
    try:
        print(f"Scoring transcript ({len(request.transcript)} chars)...")
        result = scorer.score_transcript(request.transcript)
        print(f"✓ Scoring completed: {result['overall_score']}")
        return result
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"Scoring error:\n{error_detail}")
        raise HTTPException(status_code=500, detail=f"Scoring failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
