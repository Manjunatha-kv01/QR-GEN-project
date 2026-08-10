<<<<<<< HEAD
# QR//GEN — URL to QR Code Generator + Scan Tracker

A production-grade QR code generator with scan analytics built with FastAPI and Python.

## Stack

| Layer    | Tech                          |
|----------|-------------------------------|
| Backend  | Python 3.10+, FastAPI         |
| QR Engine| `qrcode[pil]` library         |
| DB       | SQLite (zero-dependency)      |
| Frontend | Vanilla HTML/CSS/JS           |
| Server   | Uvicorn (ASGI)                |

## Features

- ✅ Generate QR codes from any URL
- ✅ Custom QR color + background color
- ✅ Optional label per QR code
- ✅ Scan tracking via redirect endpoint (`/scan/{id}`)
- ✅ Per-QR analytics: total scans + timestamped scan log
- ✅ Download QR as PNG
- ✅ History of all generated QR codes
- ✅ Delete QR codes
- ✅ REST API (fully documented at `/docs`)

## Project Structure

```
qr-generator/
├── main.py              # FastAPI app — all routes
├── requirements.txt
├── qr_store.db          # Auto-created on first run
├── qr_codes/            # Stored QR PNG files
└── static/
    └── index.html       # Single-file frontend
```

## API Endpoints

| Method | Path                    | Description                     |
|--------|-------------------------|---------------------------------|
| POST   | `/api/generate`         | Generate QR code                |
| GET    | `/api/qr/{id}/image`    | Serve QR image                  |
| GET    | `/api/qr/{id}/download` | Force-download QR PNG           |
| GET    | `/api/stats/{id}`       | Scan stats for a QR             |
| GET    | `/api/qrcodes`          | List all QR codes               |
| DELETE | `/api/qr/{id}`          | Delete a QR code                |
| GET    | `/scan/{id}`            | Track scan + redirect to URL    |

## Setup & Run

```bash
# Clone / enter directory
cd qr-generator

# Install dependencies
pip install -r requirements.txt

# Start the server
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000** in your browser.

Swagger docs available at **http://localhost:8000/docs**

## How Scan Tracking Works

When a QR code is generated, the encoded URL is not the original URL — it's a tracking redirect:

```
QR encodes → /scan/{qr_id}
           → increments scans counter in DB
           → logs timestamp + user-agent
           → 302 redirect → original URL
```

This means every scan through the QR code is tracked transparently.

## Deploy (Production)

```bash
# With gunicorn + uvicorn workers
pip install gunicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

For Docker deployment, wrap in a `Dockerfile` using `python:3.11-slim`.

