# ReadMe
My submission for Nirmaan case study.

## Prerequisites

- Python 3.12+
- pip

## Installation

1. **Install dependencies**:
```bash
pip install -r requirements.txt
```

## Setup

### 1. Add Your Rubric

Place your Excel rubric file (`.xlsx` or `.xls`) in the `data/` folder:

```
c:\Users\dapre\projects\nirmaan\data\your_rubric.xlsx
```

**Rubric Format**: The Excel file should have columns:
- Column A: Criteria (Content & Structure, Speech Rate, Language & Grammar, Clarity, Engagement)
- Column B: Metric
- Column C: Scoring Criteria
- Column D: Keywords
- Column E: Score Attributed
- Column F: Total Score

The system will automatically detect and load the first Excel file found in the `data/` folder.

## Running the System

### Terminal 1 - Backend API

```bash
cd c:\Users\dapre\projects\nirmaan
python backend-fastapi/main.py
```

The backend will start on **http://localhost:8000**

### Terminal 2 - Frontend UI

```bash
cd c:\Users\dapre\projects\nirmaan
python -m streamlit run frontend-streamlit/app.py
```

The frontend will open automatically at **http://localhost:8501**

## Usage

1. Open the Streamlit UI at http://localhost:8501
2. Paste or type a student's self-introduction transcript
3. Click **"Score Transcript"**
4. View detailed results:
   - Overall Score
   - Per-Criterion Breakdown
   - Detailed Feedback
   - Score Visualization

## Project Structure

```
c:\Users\dapre\projects\nirmaan\
├── requirements.txt          # Python dependencies
├── data/                     # Rubric files
│   └── your_rubric.xlsx     # Place your rubric here
├── scoring_engine/          # Core scoring logic
│   ├── scorer.py            # Main scoring engine
│   └── rubric_converter.py # Excel to JSON converter
├── backend-fastapi/         # FastAPI backend
│   └── main.py             # API server
└── frontend-streamlit/      # Streamlit frontend
    └── app.py              # UI application
```



## Technologies Used

- **FastAPI**: Backend API framework
- **Streamlit**: Frontend UI
- **Sentence Transformers**: Semantic similarity
- **Language Tool**: Grammar checking
- **VADER**: Sentiment analysis
- **Pandas**: Excel processing
- **Plotly**: Data visualization

## Troubleshooting

### Language Tool Errors
If you see Java-related errors, the system will automatically fall back to the public API or basic grammar checking.

### Streamlit Command Not Found
Use: `python -m streamlit run frontend-streamlit/app.py`

### Port Already in Use
- Backend (8000): Change port in `backend-fastapi/main.py`
- Frontend (8501): Use `streamlit run --server.port 8502 frontend-streamlit/app.py`

## License

MIT License
