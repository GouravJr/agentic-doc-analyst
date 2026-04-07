"""
FastAPI Backend — REST API for the Agentic Document Analyst.

Endpoints:
  POST /upload       — Upload a document
  POST /task         — Give the agent a task to execute
  GET  /documents    — List uploaded documents
  DELETE /clear      — Clear all documents
  GET  /health       — Health check
"""

import shutil
import logging
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent.config import UPLOAD_DIR
from tools.document_store import store
from agent.graph import DocumentAgent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Agentic Document Analyst",
    description="Autonomous AI agent for multi-document analysis. Upload documents, give tasks, get structured reports.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent
agent = None


def get_agent():
    global agent
    if agent is None:
        agent = DocumentAgent()
    return agent


class TaskRequest(BaseModel):
    task: str


class TaskResponse(BaseModel):
    answer: str
    steps: list[dict]
    tool_calls_count: int


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    pages: int
    method: str
    chars: int
    message: str


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "documents_loaded": store.count(),
    }


@app.post("/upload", response_model=UploadResponse)
async def upload_document(file: UploadFile = File(...)):
    allowed = {".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".bmp", ".webp"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported: {suffix}")

    file_path = UPLOAD_DIR / file.filename
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    logger.info(f"Uploaded: {file.filename}")

    try:
        doc = store.add_file(file_path)
        return UploadResponse(
            doc_id=doc.doc_id,
            filename=doc.filename,
            pages=doc.pages,
            method=doc.method,
            chars=len(doc.text),
            message=f"Processed {doc.filename}: {doc.pages} pages via {doc.method}.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/task", response_model=TaskResponse)
async def run_task(request: TaskRequest):
    if store.count() == 0:
        raise HTTPException(status_code=400, detail="No documents uploaded yet.")

    try:
        a = get_agent()
        result = a.run(request.task)
        return TaskResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/documents")
async def list_documents():
    return {"documents": store.list_documents(), "total": store.count()}


@app.delete("/clear")
async def clear_all():
    store.clear()
    for f in UPLOAD_DIR.iterdir():
        f.unlink(missing_ok=True)
    return {"message": "All documents cleared."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("agent.main:app", host="0.0.0.0", port=8000, reload=True)
