
from fastapi import FastAPI

app = FastAPI(
    title="Academic Intelligence API",
    description="An AI-powered personalized learning platform",
    version="1.0.0"
)


@app.get("/")
def read_root():
    return {
        "message": "Welcome to Academic Intelligence API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
