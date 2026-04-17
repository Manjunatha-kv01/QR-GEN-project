"""
QR Code Generator API
Author: Manjunatha | Stack: FastAPI + qrcode + SQLite
"""

import io
import uuid
import sqlite3
import qrcode
from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# ──────────────────────────────────────────────
# App Setup
# ──────────────────────────────────────────────
app = FastAPI(title="QR Code Generator", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).parent
QR_DIR = BASE_DIR / "qr_codes"
QR_DIR.mkdir(exist_ok=True)

# ──────────────────────────────────────────────
# Database (SQLite — zero-dependency persistence)
# ──────────────────────────────────────────────
DB_PATH = BASE_DIR / "qr_store.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS qr_codes (
                id          TEXT PRIMARY KEY,
                url         TEXT NOT NULL,
                label       TEXT,
                scans       INTEGER DEFAULT 0,
                created_at  TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scan_logs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                qr_id       TEXT NOT NULL,
                scanned_at  TEXT NOT NULL,
                user_agent  TEXT
            )
        """)
        conn.commit()

init_db()

# ──────────────────────────────────────────────
# Schemas
# ──────────────────────────────────────────────
class QRRequest(BaseModel):
    url: str
    label: str = ""
    fill_color: str = "#000000"
    back_color: str = "#FFFFFF"

class QRRecord(BaseModel):
    id: str
    url: str
    label: str
    scans: int
    created_at: str

# ──────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────
def make_qr_image(data: str, fill: str, back: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=12,
        border=4,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color=fill, back_color=back)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.read()

# ──────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────

@app.post("/api/generate", response_model=QRRecord)
def generate_qr(body: QRRequest):
    """Generate a QR code and persist it."""
    qr_id = str(uuid.uuid4())[:8]
    # Encode a scan-tracking redirect URL
    scan_url = f"/scan/{qr_id}"
    img_bytes = make_qr_image(scan_url, body.fill_color, body.back_color)

    qr_path = QR_DIR / f"{qr_id}.png"
    qr_path.write_bytes(img_bytes)

    now = datetime.utcnow().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO qr_codes (id, url, label, scans, created_at) VALUES (?,?,?,0,?)",
            (qr_id, body.url, body.label or body.url[:40], now),
        )
        conn.commit()

    return QRRecord(id=qr_id, url=body.url, label=body.label or body.url[:40], scans=0, created_at=now)


@app.get("/api/qr/{qr_id}/image")
def get_qr_image(qr_id: str):
    """Return the QR code PNG."""
    path = QR_DIR / f"{qr_id}.png"
    if not path.exists():
        raise HTTPException(404, "QR code not found")
    return FileResponse(path, media_type="image/png", filename=f"qr_{qr_id}.png")


@app.get("/api/qr/{qr_id}/download")
def download_qr(qr_id: str):
    """Force-download the QR code PNG."""
    path = QR_DIR / f"{qr_id}.png"
    if not path.exists():
        raise HTTPException(404, "QR code not found")
    return FileResponse(
        path,
        media_type="image/png",
        filename=f"qr_{qr_id}.png",
        headers={"Content-Disposition": f'attachment; filename="qr_{qr_id}.png"'},
    )


@app.get("/scan/{qr_id}")
def scan_redirect(qr_id: str, request: Request):
    """Track scan and redirect to the original URL."""
    with get_db() as conn:
        row = conn.execute("SELECT url FROM qr_codes WHERE id=?", (qr_id,)).fetchone()
        if not row:
            raise HTTPException(404, "QR not found")
        conn.execute("UPDATE qr_codes SET scans = scans + 1 WHERE id=?", (qr_id,))
        conn.execute(
            "INSERT INTO scan_logs (qr_id, scanned_at, user_agent) VALUES (?,?,?)",
            (qr_id, datetime.utcnow().isoformat(), request.headers.get("user-agent", "")),
        )
        conn.commit()
    return RedirectResponse(url=row["url"])


@app.get("/api/stats/{qr_id}")
def get_stats(qr_id: str):
    """Return scan stats for a QR code."""
    with get_db() as conn:
        row = conn.execute("SELECT * FROM qr_codes WHERE id=?", (qr_id,)).fetchone()
        if not row:
            raise HTTPException(404, "QR not found")
        logs = conn.execute(
            "SELECT scanned_at FROM scan_logs WHERE qr_id=? ORDER BY scanned_at DESC LIMIT 20",
            (qr_id,),
        ).fetchall()
    return {
        "id": row["id"],
        "url": row["url"],
        "label": row["label"],
        "scans": row["scans"],
        "created_at": row["created_at"],
        "recent_scans": [l["scanned_at"] for l in logs],
    }


@app.get("/api/qrcodes")
def list_qrcodes():
    """List all generated QR codes."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, url, label, scans, created_at FROM qr_codes ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


@app.delete("/api/qr/{qr_id}")
def delete_qr(qr_id: str):
    """Delete a QR code."""
    path = QR_DIR / f"{qr_id}.png"
    path.unlink(missing_ok=True)
    with get_db() as conn:
        conn.execute("DELETE FROM qr_codes WHERE id=?", (qr_id,))
        conn.execute("DELETE FROM scan_logs WHERE qr_id=?", (qr_id,))
        conn.commit()
    return {"deleted": qr_id}


# ──────────────────────────────────────────────
# Serve frontend
# ──────────────────────────────────────────────
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

@app.get("/")
def root():
    return FileResponse(BASE_DIR / "static" / "index.html")
