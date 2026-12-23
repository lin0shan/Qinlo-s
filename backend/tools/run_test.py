"""启动服务器并运行冒烟测试"""
import subprocess
import sys
import time
from pathlib import Path

import smoke_test

BACKEND_DIR = Path(__file__).resolve().parent.parent
PORT = 8000

server_process = subprocess.Popen(
    [sys.executable, "-m", "uvicorn", "app.main:app",
     "--host", "127.0.0.1", "--port", str(PORT)],
    cwd=str(BACKEND_DIR),
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)

time.sleep(5)

ok = smoke_test.main()

server_process.terminate()
server_process.wait()
sys.exit(ok)
