from fastapi import FastAPI
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = FastAPI(title="Pipelined API")

# ── Routers ──────────────────────────────────────────────────────
from routers.auth import router as auth_router
from routers.projects import router as projects_router

app.include_router(auth_router)
app.include_router(projects_router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
