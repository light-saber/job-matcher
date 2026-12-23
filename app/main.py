"""FastAPI routes for Job Matcher."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, model_validator

from . import db
from .fetch import BlockedJobPage, fetch_job_text
from .resume import parse_resume
from .score import score_match


STATIC = Path(__file__).parent / "static"
MAX_FILE_BYTES = 5 * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Job Matcher", lifespan=lifespan)


class AnalyzeRequest(BaseModel):
    resume_id: int
    job_url: str | None = None
    job_text: str | None = None

    @model_validator(mode="after")
    def exactly_one_source(self):
        if bool(self.job_url and self.job_url.strip()) == bool(self.job_text and self.job_text.strip()):
            raise ValueError("Provide exactly one of job_url or job_text.")
        return self


@app.get("/")
async def index():
    return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))


@app.get("/favicon.ico")
async def favicon():
    return Response(status_code=204)


@app.get("/static/{filename}")
async def static_file(filename: str):
    media_types = {"styles.css": "text/css", "app.js": "application/javascript"}
    if filename not in media_types:
        raise HTTPException(404, "File not found.")
    return Response((STATIC / filename).read_bytes(), media_type=media_types[filename])


@app.get("/api/health")
async def health():
    return {"ok": True}


@app.post("/api/resume")
async def upload_resume(file: UploadFile = File(...)):
    content = await file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(413, "Resume must be 5 MB or smaller.")
    try:
        text = parse_resume(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    resume_id = db.save_resume(file.filename or "resume", text)
    return {"resume_id": resume_id, "filename": file.filename, "chars": len(text), "preview": text[:500]}


@app.post("/api/analyze")
async def analyze(request: AnalyzeRequest):
    resume = db.get_resume(request.resume_id)
    if resume is None:
        raise HTTPException(404, "Resume not found. Upload it again.")
    if request.job_url:
        try:
            job_text = fetch_job_text(request.job_url.strip())
        except BlockedJobPage as exc:
            return JSONResponse(status_code=422, content={"error": "blocked", "message": str(exc),
                                                          "hint": "paste the job description instead"})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    else:
        job_text = request.job_text.strip()
    if len(job_text) < 30:
        raise HTTPException(422, "Job description is too short to analyze.")
    result = score_match(resume["text"], job_text)
    analysis_id = db.save_analysis(request.resume_id, request.job_url, job_text, result)
    return {"id": analysis_id, "resume_id": request.resume_id, "job_url": request.job_url,
            "job_text": job_text, "filename": resume["filename"], "result": result}


@app.get("/api/analyses")
async def analyses(limit: int = 20):
    return db.recent_analyses(max(1, min(limit, 100)))
