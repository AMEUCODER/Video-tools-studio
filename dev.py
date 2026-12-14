"""Start everything for development with one command:   python dev.py

  backend   http://127.0.0.1:8000   restarts automatically when you edit or add a tool in DesktopApp/
  web app   http://localhost:5173   discovers any new tool from /api/tools automatically
"""
from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        os.killpg(process.pid, signal.SIGTERM)
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm") or shutil.which("npm")
    if npm is None:
        print("Node.js is not installed (npm not found). Install it from https://nodejs.org and run again.")
        return 1
    if not (ROOT / "frontend" / "node_modules").exists():
        print("First run: installing the web app's packages...")
        if subprocess.run([npm, "install"], cwd=ROOT / "frontend").returncode != 0:
            return 1

    own_group = {} if sys.platform == "win32" else {"start_new_session": True}
    backend = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "main:app",
            "--port",
            "8000",
            "--reload",
            "--reload-dir",
            ".",
            "--reload-dir",
            "../DesktopApp",
        ],
        cwd=ROOT / "backend",
        **own_group,
    )
    web = subprocess.Popen([npm, "run", "dev"], cwd=ROOT / "frontend", **own_group)
    print("\nBackend  http://127.0.0.1:8000/api/health\nWeb app  http://localhost:5173\nCtrl+C to stop.\n")
    try:
        while backend.poll() is None and web.poll() is None:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stop(web)
        stop(backend)
    return 0


if __name__ == "__main__":
    sys.exit(main())
