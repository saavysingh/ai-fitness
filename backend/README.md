# AI Fitness Assistant Backend

A FastAPI-based backend service for the AI Fitness Assistant.

## Prerequisites

- Python 3.11

## Getting Started

1. Create and activate virtual environment:
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
cp .env.example .env
```

4. Start the development server:
```bash
uvicorn app.main:app --reload
```

## Test Endpoints

Once the server is running, you can test the following endpoints:

- Health check: `GET http://localhost:8000/health`
- Root endpoint: `GET http://localhost:8000/`
