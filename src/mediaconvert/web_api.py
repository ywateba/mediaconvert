import os
import uuid
import threading
from typing import List, Optional
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path

from mediaconvert.local_jobs import run_local_pipeline
from mediaconvert.settings import JOB_TYPES
from mediaconvert.history import get_history

app = FastAPI(title="MediaConvert Local API")

# Enable CORS for the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job store and settings
jobs = {}
settings = {
    "default_dest_folder": "C:\\Users\\YAI14\\Music\\jobs\\output",
    "hf_token": os.getenv("HF_TOKEN", "")
}

class JobRequest(BaseModel):
    job_type: str
    preset: Optional[str] = None
    input_files: List[str]
    dest_folder: str
    use_gpu: bool = False
    transcribe: bool = False
    language: str = "en"
    whisper_model: str = "base"
    transcriber: str = "whisper"
    mms_model: str = "facebook/mms-1b-all"

@app.get("/config")
def get_config():
    from mediaconvert.settings import PRESETS
    return {
        "job_types": JOB_TYPES,
        "presets": PRESETS,
        "languages": ["en", "fr", "es", "yor", "ewe", "ibo", "ha"],
        "transcribers": ["whisper", "mms"],
        "whisper_models": ["tiny", "base", "small", "medium", "large"]
    }

@app.get("/jobs")
def list_jobs():
    return list(jobs.values())

@app.get("/history")
def list_history():
    return get_history()

@app.get("/settings")
def get_settings():
    return settings

@app.post("/settings")
def update_settings(new_settings: dict):
    settings.update(new_settings)
    return settings

def run_job_background(job_id: str, req: JobRequest):
    try:
        jobs[job_id]["status"] = "processing"
        run_local_pipeline(
            job_type=req.job_type,
            preset=req.preset,
            input_files=req.input_files,
            dest_folder=req.dest_folder,
            use_gpu=req.use_gpu,
            transcribe=req.transcribe,
            language=req.language,
            whisper_model=req.whisper_model,
            transcriber=req.transcriber,
            mms_model=req.mms_model
        )
        jobs[job_id]["status"] = "completed"
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)

@app.post("/jobs")
def create_job(req: JobRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "id": job_id,
        "status": "queued",
        "params": req.dict()
    }
    background_tasks.add_task(run_job_background, job_id, req)
    return {"job_id": job_id}

@app.get("/files/browse")
def browse_files(path: str = "."):
    """Simple file browser for selecting input files."""
    try:
        p = Path(path).resolve()
        items = []
        for item in p.iterdir():
            items.append({
                "name": item.name,
                "path": str(item.absolute()),
                "is_dir": item.is_dir(),
                "size": item.stat().st_size if not item.is_dir() else None
            })
        return {"current_path": str(p), "items": items}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
