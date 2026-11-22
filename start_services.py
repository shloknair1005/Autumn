import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
if not VENV_PYTHON.exists():
    VENV_PYTHON = Path(sys.executable)

SERVICES = [
    ("gateway", "services.gateway.main:app", 8000),
    ("orchestrator", "services.orchestrator.main:app", 8101),
    ("ingestion", "services.ingestion.main:app", 8102),
    ("svc_blog", "services.svc_blog.main:app", 8103),
    ("svc_carousel", "services.svc_carousel.main:app", 8104),
    ("svc_video", "services.svc_video.main:app", 8105),
    ("scheduler", "services.scheduler.main:app", 8106),
    ("publisher", "services.publisher.main:app", 8107),
    ("svc_images", "services.svc_images.main:app", 8108),
]

pids = []
logs_dir = ROOT / "logs"
logs_dir.mkdir(exist_ok=True)

DETACHED_FLAGS = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

env = os.environ.copy()
env["PYTHONPATH"] = str(ROOT)

for name, module, port in SERVICES:
    out = open(logs_dir / f"{name}.log", "w", encoding="utf-8")
    err = open(logs_dir / f"{name}_err.log", "w", encoding="utf-8")
    cmd = [str(VENV_PYTHON), "-m", "uvicorn", module, "--port", str(port), "--host", "127.0.0.1"]
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        env=env,
        stdout=out,
        stderr=err,
        creationflags=DETACHED_FLAGS,
        close_fds=True,
    )
    pids.append(str(proc.pid))
    print(f"Started {name} on port {port} (PID: {proc.pid})")

(ROOT / ".pids").write_text("\n".join(pids), encoding="utf-8")
print("All 9 services started successfully.")

if __name__ == "__main__":
    import time
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        for p in pids:
            try:
                subprocess.run(["taskkill", "/F", "/PID", p], capture_output=True)
            except Exception:
                pass


