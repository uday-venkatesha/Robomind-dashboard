"""Start the local API and dashboard together; stop both with Ctrl+C."""
import signal, socket, subprocess, sys, time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for port in (8000,5173):
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1',port))==0:
            sys.exit(f'Port {port} is already in use. The app may already be running; stop its existing process before starting a second copy.')
children=[]
def stop(*_):
    for p in children:
        if p.poll() is None:p.terminate()
    for p in children:
        try:p.wait(timeout=10)
        except subprocess.TimeoutExpired:p.kill();p.wait()
signal.signal(signal.SIGTERM,lambda *a:sys.exit(0))
try:
    children.append(subprocess.Popen([sys.executable,'-m','uvicorn','robomind.sessions:create_app','--factory','--host','127.0.0.1','--port','8000'],cwd=root))
    children.append(subprocess.Popen(['npm','run','dev'],cwd=root/'web'))
    print('RoboMind: http://127.0.0.1:5173 — Ctrl+C stops the local services.',flush=True)
    while all(p.poll() is None for p in children):time.sleep(.5)
except KeyboardInterrupt:pass
finally:stop()
