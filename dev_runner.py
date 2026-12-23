import os
import signal
import subprocess
import sys
import time

def cleanup_stale_processes():
    current_pid = os.getpid()
    try:
        # Read all /proc entries to find any python processes running streamlit
        for pid_dir in os.listdir("/proc"):
            if not pid_dir.isdigit():
                continue
            pid = int(pid_dir)
            if pid == current_pid:
                continue
            try:
                cmdline_path = f"/proc/{pid}/cmdline"
                if os.path.exists(cmdline_path):
                    with open(cmdline_path, "rb") as f:
                        cmd = f.read().decode("utf-8", errors="ignore")
                        if "streamlit run" in cmd:
                            os.kill(pid, signal.SIGKILL)
            except Exception:
                continue
    except Exception:
        pass
    time.sleep(0.3)

def main():
    cleanup_stale_processes()

    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        "app.py",
        "--server.port", "3000",
        "--server.address", "0.0.0.0",
        "--server.headless", "true"
    ]

    proc = subprocess.Popen(cmd)

    def handle_signal(sig, frame):
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    ret = proc.wait()
    sys.exit(ret)

if __name__ == "__main__":
    main()
