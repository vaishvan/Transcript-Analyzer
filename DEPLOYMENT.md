# Deployment Checklist

## Pre-Deployment

- [ ] Add your rubric Excel file to `data/` folder
- [ ] Test locally (both backend and frontend working)
- [ ] Commit all changes to Git
- [ ] Push to GitHub repository

## Backend Deployment (Render)

- [ ] Sign up/login to [render.com](https://render.com)
- [ ] Create new Web Service
- [ ] Connect GitHub repository
- [ ] Configure:
  - Name: `nirmaan-backend`
  - Environment: Python 3
  - Build Command: `pip install -r requirements.txt`
  - Start Command: `uvicorn backend-fastapi.main:app --host 0.0.0.0 --port $PORT`
  - Plan: Free
- [ ] Deploy and wait for completion
- [ ] Copy backend URL (e.g., `https://nirmaan-backend.onrender.com`)
- [ ] Test backend: Visit `https://your-backend-url.onrender.com/` (should see status: running)

## Frontend Deployment (Streamlit Cloud)

- [ ] Sign up/login to [share.streamlit.io](https://share.streamlit.io)
- [ ] Click "New app"
- [ ] Select GitHub repository
- [ ] Configure:
  - Main file: `frontend-streamlit/app.py`
  - Python version: 3.12
- [ ] Add Secrets in Settings:
  ```toml
  API_URL = "https://your-backend-url.onrender.com"
  ```
- [ ] Deploy
- [ ] Wait for deployment (2-3 minutes)
- [ ] Test frontend: Open your Streamlit app URL

## Post-Deployment Testing

- [ ] Submit a test transcript
- [ ] Verify scoring works correctly
- [ ] Check all 5 criteria are evaluated
- [ ] Confirm feedback is displayed properly
- [ ] Test with different transcript lengths

## Troubleshooting

### Backend Issues
- **500 Error**: Check Render logs for Python errors
- **Slow Response**: First request wakes up free tier (30s delay is normal)
- **Module Not Found**: Verify all dependencies in requirements.txt

### Frontend Issues
- **Connection Error**: Verify API_URL in Streamlit secrets
- **CORS Error**: Check backend CORS settings
- **Import Error**: Ensure all packages in requirements.txt

### Common Fixes
1. **Render sleeping**: Wait 30s for first request
2. **API URL mismatch**: Update Streamlit secrets with correct URL
3. **Missing rubric**: Ensure Excel file is in `data/` and pushed to GitHub
