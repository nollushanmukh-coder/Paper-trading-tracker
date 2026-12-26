
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Paper Trading Tracker API is running!"}
    
@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "application": "Paper Trading Tracker"
    }