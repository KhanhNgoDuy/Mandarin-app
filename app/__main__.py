import os
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .main import create_app

PORT = int(os.environ.get("MANDARIN_PORT", "8765"))
DB = os.environ.get("MANDARIN_DB") or Path(__file__).resolve().parent.parent / "data" / "app.db"
app = create_app(DB)
if not os.environ.get("MANDARIN_NO_BROWSER"):
    threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
