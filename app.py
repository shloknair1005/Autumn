"""Autumn application entry point.

Runs database migrations and starts all 9 Autumn microservices:
  - gateway      (8000) -> Web UI & API Gateway
  - orchestrator (8101) -> LangGraph workflow runner
  - ingestion    (8102) -> Subtitles, audio/video whisper & web search
  - svc_blog     (8103) -> Long-form blog generation
  - svc_carousel (8104) -> Carousel slide deck generator
  - svc_video    (8105) -> Video generation (TTS + frames + FFmpeg)
  - scheduler    (8106) -> Post scheduler and dispatch worker
  - publisher    (8107) -> Platform adapters (Mastodon, X, LinkedIn, FB, IG)
  - svc_images   (8108) -> Pillow & AI image rendering
"""

import atexit
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import List

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from shared.config import PORTS
from shared.db import apply_migrations

# Expose gateway FastAPI app for ASGI servers (e.g. uvicorn app:app)
from services.gateway.main import app  # noqa: F401

SERVICES = [
    {"name": "gateway",      "module": "services.gateway.main:app",      "port": PORTS["gateway"]},
    {"name": "orchestrator", "module": "services.orchestrator.main:app", "port": PORTS["orchestrator"]},
    {"name": "ingestion",    "module": "services.ingestion.main:app",    "port": PORTS["ingestion"]},
    {"name": "svc_blog",     "module": "services.svc_blog.main:app",     "port": PORTS["svc_blog"]},
    {"name": "svc_carousel", "module": "services.svc_carousel.main:app", "port": PORTS["svc_carousel"]},
    {"name": "svc_video",    "module": "services.svc_video.main:app",    "port": PORTS["svc_video"]},
    {"name": "scheduler",    "module": "services.scheduler.main:app",    "port": PORTS["scheduler"]},
    {"name": "publisher",    "module": "services.publisher.main:app",    "port": PORTS["publisher"]},
    {"name": "svc_images",   "module": "services.svc_images.main:app",   "port": PORTS["svc_images"]},
]

PID_FILE = ROOT_DIR / ".pids"
active_processes: List[subprocess.Popen] = []


def stop_all_services() -> None:
    """Terminate all spawned microservice processes."""
    if not active_processes:
        return

    print("\nStopping all Autumn services...")
    for proc in active_processes:
        if proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    # Wait up to 3 seconds for graceful exit, then force kill
    time.sleep(1)
    for proc in active_processes:
        if proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass

    active_processes.clear()

    if PID_FILE.exists():
        try:
            PID_FILE.unlink()
        except Exception:
            pass
    print("All Autumn services stopped.")


def handle_signal(sig, frame):
    stop_all_services()
    sys.exit(0)


def start() -> None:
    """Apply migrations and start all Autumn microservices."""
    print("=" * 60)
    print("  Autumn - Content Repurposing Platform")
    print("=" * 60)

    # 1. Apply database migrations
    print("\n[1/3] Applying database migrations...")
    applied = apply_migrations()
    if applied:
        print(f"      Applied migrations: {applied}")
    else:
        print("      Database is up to date.")

    # 2. Cleanup stale PID file if present
    if PID_FILE.exists():
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    pid_str = line.strip()
                    if pid_str.isdigit():
                        try:
                            os.kill(int(pid_str), signal.SIGTERM)
                        except OSError:
                            pass
            PID_FILE.unlink()
        except Exception:
            pass

    # Register exit handlers
    atexit.register(stop_all_services)
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # 3. Launch each microservice
    print(f"\n[2/3] Starting {len(SERVICES)} microservices...")
    venv_python = ROOT_DIR / ".venv" / "Scripts" / "python.exe"
    python_exe = str(venv_python) if venv_python.exists() else sys.executable
    pids = []

    for svc in SERVICES:
        cmd = [
            python_exe,
            "-m",
            "uvicorn",
            svc["module"],
            "--host",
            "127.0.0.1",
            "--port",
            str(svc["port"]),
            "--log-level",
            "warning",
        ]
        proc = subprocess.Popen(cmd, cwd=str(ROOT_DIR))
        active_processes.append(proc)
        pids.append(proc.pid)
        print(f"      -> {svc['name']:<14} on http://127.0.0.1:{svc['port']} (PID: {proc.pid})")

    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(str(p) for p in pids))

    print("\n[3/3] Ready!")
    print("-" * 60)
    print("  Gateway Web UI : http://127.0.0.1:8000")
    print("  Press Ctrl+C to stop all services.")
    print("-" * 60)

    # Keep main process alive while child processes run
    try:
        while True:
            time.sleep(1)
            # Check if any child unexpectedly died
            for svc, proc in zip(SERVICES, active_processes):
                ret = proc.poll()
                if ret is not None:
                    print(f"\n[WARNING] Service '{svc['name']}' exited with code {ret}")
    except KeyboardInterrupt:
        pass
    finally:
        stop_all_services()


if __name__ == "__main__":
    start()
