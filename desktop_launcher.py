"""
Desktop launcher for Grand Content Hub V3.

Used by PyInstaller to build a Windows .exe that starts the local Streamlit
server and opens the app in the user's default browser.
"""
from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from threading import Timer


def base_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent


def open_browser() -> None:
    webbrowser.open("http://localhost:8501")


def main() -> None:
    root = base_dir()
    app_path = root / "app.py"
    os.chdir(root)
    Timer(2.5, open_browser).start()
    from streamlit.web import cli as stcli
    sys.argv = [
        "streamlit",
        "run",
        str(app_path),
        "--server.port=8501",
        "--server.address=127.0.0.1",
        "--browser.gatherUsageStats=false",
    ]
    stcli.main()


if __name__ == "__main__":
    main()
