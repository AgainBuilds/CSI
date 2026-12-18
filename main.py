import os
import json
import uuid
import mimetypes
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException, Header, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from github_sync import GitHubStore, GitHubStoreError

REPO = os.getenv("GITHUB_REPO", "AgainBuilds/CSI")
BRANCH = os.getenv("GITHUB_BRANCH", "main")
TOKEN = os.getenv("GITHUB_TOKEN", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))

DATA_FILES = {
    "courses": "courses.json",
    "assignments": "assignments.json",
    "projects": "projects.json",
    "questions": "questions.json",
    "recommendations": "recommendations.json",
    "contributors": "contributors.json",
}
store = GitHubStore(REPO, BRANCH, TOKEN)

app = FastAPI(title="Campus Correct API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

class QuestionIn(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    course: str = Field(min_length=2, max_length=40)
    author: str = Field(default="Anonymous", max_length=40)
    body: str = Field(min_length=5, max_length=2000)

class LoginIn(BaseModel):
    password: str

def require_admin(authorization: str | None):
    if not ADMIN_PASSWORD:
        raise HTTPException(503, "Admin access is not configured. Set ADMIN_PASSWORD on the backend.")
    expected = f"Bearer {ADMIN_PASSWORD}"
    if not authorization or authorization != expected:
        raise HTTPException(401, "Invalid admin credentials.")

def read_collection(name: str) -> list:
    path = DATA_FILES[name]
    try:
        value = store.read_json(path, default=[])
    except GitHubStoreError as exc:
        raise HTTPException(502, str(exc))
    if not isinstance(value, list):
        raise HTTPException(500, f"{path} must contain a JSON array.")
    return value

def write_collection(name: str, value: list):
    try:
        store.write_json(DATA_FILES[name], value, f"Update {DATA_FILES[name]}")
    except GitHubStoreError as exc:
        raise HTTPException(502, str(exc))

@app.get("/")
def health():
    return {"name": "Campus Correct API", "status": "ok", "storage": "GitHub Contents API", "repository": REPO}

@app.get("/api/health")
def api_health():
    return {"status": "ok", "storage": "github", "repository": REPO, "branch": BRANCH}

@app.post("/api/admin/login")
def admin_login(payload: LoginIn):
    if not ADMIN_PASSWORD:
        raise HTTPException(503, "Admin access is not configured.")
    if payload.password != ADMIN_PASSWORD:
        raise HTTPException(401, "Incorrect password.")
    return {"token": ADMIN_PASSWORD, "message": "Authenticated."}

@app.get("/api/{collection}")
def public_collection(collection: str):
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    return read_collection(collection)

@app.post("/api/questions")
def submit_question(payload: QuestionIn):
    questions = read_collection("questions")
    question = {
        "id": str(uuid.uuid4()),
        "title": payload.title.strip(),
        "course": payload.course.strip(),
        "author": payload.author.strip() or "Anonymous",
        "body": payload.body.strip(),
        "createdAt": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "status": "published",
    }
    questions.insert(0, question)
    write_collection("questions", questions)
    return {"message": "Question submitted.", "question": question}

@app.get("/api/admin/{collection}")
def admin_get_collection(collection: str, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    return read_collection(collection)

@app.put("/api/admin/{collection}")
def admin_replace_collection(collection: str, items: list[Any], authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    if not all(isinstance(item, dict) for item in items):
        raise HTTPException(400, "Every collection item must be a JSON object.")
    write_collection(collection, items)
    return {"message": f"{collection} saved.", "count": len(items)}

@app.post("/api/admin/{collection}")
def admin_add_item(collection: str, item: dict, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    items = read_collection(collection)
    item = dict(item)
    item.setdefault("id", str(uuid.uuid4()))
    items.insert(0, item)
    write_collection(collection, items)
    return {"message": "Item added.", "item": item}

@app.put("/api/admin/{collection}/{item_id}")
def admin_update_item(collection: str, item_id: str, item: dict, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    items = read_collection(collection)
    for index, old in enumerate(items):
        if str(old.get("id", "")) == item_id:
            updated = dict(item)
            updated["id"] = item_id
            items[index] = updated
            write_collection(collection, items)
            return {"message": "Item updated.", "item": updated}
    raise HTTPException(404, "Item not found.")

@app.delete("/api/admin/{collection}/{item_id}")
def admin_delete_item(collection: str, item_id: str, authorization: str | None = Header(default=None)):
    require_admin(authorization)
    if collection not in DATA_FILES:
        raise HTTPException(404, "Collection not found.")
    items = read_collection(collection)
    updated = [x for x in items if str(x.get("id", "")) != item_id]
    if len(updated) == len(items):
        raise HTTPException(404, "Item not found.")
    write_collection(collection, updated)
    return {"message": "Item deleted."}

@app.post("/api/admin/upload")
async def admin_upload(
    file: UploadFile = File(...),
    authorization: str | None = Header(default=None),
):
    require_admin(authorization)
    raw = await file.read()
    if not raw:
        raise HTTPException(400, "The selected file is empty.")
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Maximum upload size is {MAX_UPLOAD_MB} MB.")
    original = Path(file.filename or "upload.bin").name
    suffix = Path(original).suffix[:12]
    safe_name = f"upload-{uuid.uuid4().hex}{suffix}"
    mime = file.content_type or mimetypes.guess_type(original)[0] or "application/octet-stream"
    try:
        result = store.write_bytes(safe_name, raw, f"Upload {original}")
    except GitHubStoreError as exc:
        raise HTTPException(502, str(exc))
    record = {
        "id": str(uuid.uuid4()),
        "filename": safe_name,
        "originalName": original,
        "contentType": mime,
        "size": len(raw),
        "url": f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{safe_name}",
    }
    try:
        upload_index = store.read_json("uploads.json", default=[])
        if not isinstance(upload_index, list):
            upload_index = []
        upload_index.insert(0, record)
        store.write_json("uploads.json", upload_index, "Register uploaded file")
    except GitHubStoreError as exc:
        raise HTTPException(502, f"File was uploaded, but uploads.json could not be updated: {exc}")
    return {"message": "File uploaded and registered at the repository root.", "file": record, "commit": result}
