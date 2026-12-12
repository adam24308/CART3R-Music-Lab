import os, uuid, secrets
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form, Header, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import create_engine, String, Boolean, select, or_
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

BASE = Path(__file__).parent.resolve()
MEDIA = BASE / "media"
MEDIA.mkdir(exist_ok=True)
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE / 'music.db'}")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(100 * 1024 * 1024)))
ALLOWED_EXTENSIONS = {".mp3", ".ogg", ".wav", ".m4a", ".flac", ".aac"}

engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
Session = sessionmaker(bind=engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Track(Base):
    __tablename__ = "tracks"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), index=True)
    artist: Mapped[str] = mapped_column(String(200), index=True)
    album: Mapped[str] = mapped_column(String(200), default="")
    filename: Mapped[str] = mapped_column(String(255), unique=True)
    content_type: Mapped[str] = mapped_column(String(100), default="audio/mpeg")
    downloadable: Mapped[bool] = mapped_column(Boolean, default=False)
    rights_note: Mapped[str] = mapped_column(String(500), default="")

Base.metadata.create_all(engine)

app = FastAPI(title="CART3R Music Lab", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE / "static" / "index.html").read_text(encoding="utf-8")

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "CART3R Music Lab"}

@app.get("/api/tracks")
def search_tracks(q: str = Query(default="", max_length=100), limit: int = Query(default=50, ge=1, le=100)):
    with Session() as db:
        stmt = select(Track).order_by(Track.artist, Track.title).limit(limit)
        if q.strip():
            term = f"%{q.strip()}%"
            stmt = select(Track).where(or_(Track.title.ilike(term), Track.artist.ilike(term), Track.album.ilike(term))).order_by(Track.artist, Track.title).limit(limit)
        tracks = db.scalars(stmt).all()
        return [{"id": t.id, "title": t.title, "artist": t.artist, "album": t.album,
                 "stream_url": f"/api/tracks/{t.id}/stream", "downloadable": t.downloadable}
                for t in tracks]

@app.get("/api/tracks/{track_id}/stream")
def stream_track(track_id: str):
    with Session() as db:
        track = db.get(Track, track_id)
        if not track:
            raise HTTPException(404, "Track not found")
        path = MEDIA / track.filename
        if not path.is_file():
            raise HTTPException(404, "Audio file missing")
        return FileResponse(path, media_type=track.content_type, filename=None,
                            headers={"Cache-Control": "private, max-age=3600", "Accept-Ranges": "bytes"})

@app.get("/api/tracks/{track_id}/download")
def download_track(track_id: str):
    with Session() as db:
        track = db.get(Track, track_id)
        if not track or not track.downloadable:
            raise HTTPException(403, "This track is stream-only or unavailable")
        path = MEDIA / track.filename
        if not path.is_file():
            raise HTTPException(404, "Audio file missing")
        safe_name = f"{track.artist} - {track.title}{Path(track.filename).suffix}"
        return FileResponse(path, media_type=track.content_type, filename=safe_name)

@app.post("/api/admin/tracks", status_code=201)
async def upload_track(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=200),
    artist: str = Form(..., min_length=1, max_length=200),
    album: str = Form(default="", max_length=200),
    downloadable: bool = Form(default=False),
    rights_note: str = Form(default="", max_length=500),
    x_admin_token: Optional[str] = Header(default=None)
):
    if not ADMIN_TOKEN or not x_admin_token or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(401, "Invalid admin credentials")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(415, "Unsupported audio format")
    track_id = str(uuid.uuid4())
    stored_name = f"{track_id}{ext}"
    destination = MEDIA / stored_name
    size = 0
    try:
        with destination.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Upload exceeds configured size limit")
                out.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    if size == 0:
        destination.unlink(missing_ok=True)
        raise HTTPException(400, "Empty audio file")
    content_type = file.content_type or "application/octet-stream"
    track = Track(id=track_id, title=title.strip(), artist=artist.strip(), album=album.strip(),
                  filename=stored_name, content_type=content_type,
                  downloadable=downloadable, rights_note=rights_note.strip())
    with Session() as db:
        db.add(track)
        db.commit()
    return {"id": track_id, "message": "Track added"}

@app.delete("/api/admin/tracks/{track_id}")
def delete_track(track_id: str, x_admin_token: Optional[str] = Header(default=None)):
    if not ADMIN_TOKEN or not x_admin_token or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(401, "Invalid admin credentials")
    with Session() as db:
        track = db.get(Track, track_id)
        if not track:
            raise HTTPException(404, "Track not found")
        (MEDIA / track.filename).unlink(missing_ok=True)
        db.delete(track)
        db.commit()
    return {"message": "Track deleted"}
