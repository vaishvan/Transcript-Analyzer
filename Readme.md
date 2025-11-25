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

## Deployment

### Backend Deployment (Render)

1. **Push to GitHub**:
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/yourusername/nirmaan.git
git push -u origin main
```

2. **Deploy on Render**:
   - Go to [render.com](https://render.com) and sign in
   - Click **"New +"** → **"Web Service"**
   - Connect your GitHub repository
   - Configure:
     - **Name**: nirmaan-backend
     - **Environment**: Python 3
     - **Build Command**: `pip install -r requirements.txt`
     - **Start Command**: `uvicorn backend-fastapi.main:app --host 0.0.0.0 --port $PORT`
     - **Plan**: Free
   - Click **"Create Web Service"**
   - Wait for deployment (5-10 minutes)
   - Copy your backend URL (e.g., `https://nirmaan-backend.onrender.com`)

3. **Upload Rubric**:
   - Add your Excel rubric file to the `data/` folder in your repository
   - Commit and push:
   ```bash
   git add data/your_rubric.xlsx
   git commit -m "Add rubric file"
   git push
   ```

### Frontend Deployment (Streamlit Cloud)

1. **Configure Streamlit Secrets**:
   - Go to [share.streamlit.io](https://share.streamlit.io)
   - Click **"New app"**
   - Select your GitHub repository
   - Set:
     - **Main file path**: `frontend-streamlit/app.py`
     - **Python version**: 3.12
   
2. **Add Environment Variable**:
   - In Streamlit Cloud, go to **"Settings"** → **"Secrets"**
   - Add:
   ```toml
   API_URL = "https://your-backend-url.onrender.com"
   ```
   - Replace with your actual Render backend URL

3. **Deploy**:
   - Click **"Deploy"**
   - Wait 2-3 minutes for deployment
   - Your app will be live at `https://yourusername-nirmaan.streamlit.app`

### Important Notes

- **Render Free Tier**: Backend may sleep after inactivity (takes 30s to wake up on first request)
- **Large Files**: Ensure your rubric file is < 100MB
- **API URL**: Update the `API_URL` in Streamlit secrets after backend deployment
- **CORS**: The backend allows all origins (`*`). For production, restrict to your Streamlit app URL

### Testing Deployment

1. Open your Streamlit app URL
2. Paste a test transcript
3. Click "Score Transcript"
4. If it takes 30+ seconds on first try, the backend is waking up from sleep

## Local Development

- Run the backend and frontend locally
- Test the system with sample data

## License

MIT License
