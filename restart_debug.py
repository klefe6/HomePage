"""
Purpose: Kill and restart debug.py service dashboard
Author: Kevin Lefebvre
Last Updated: 2026-01-20

Kills any existing debug.py process and restarts it.
"""

import os
import sys
import time
import subprocess
import psutil
from pathlib import Path


def kill_processes_by_name(script_name: str) -> list[int]:
    """Kill all processes running the specified script."""
    killed_pids = []
    
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            cmdline = proc.info.get('cmdline', [])
            if cmdline and any(script_name in str(arg) for arg in cmdline):
                pid = proc.info['pid']
                print(f"[KILL] Found process {pid} running {script_name}")
                
                # Kill the process tree
                try:
                    parent = psutil.Process(pid)
                    for child in parent.children(recursive=True):
                        child.kill()
                    parent.kill()
                    killed_pids.append(pid)
                    print(f"[KILL] ✅ Killed process {pid} and children")
                except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                    print(f"[KILL] ⚠️  Could not kill process {pid}: {e}")
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    
    return killed_pids


def kill_processes_by_port(port: int) -> list[int]:
    """Kill all processes using the specified port."""
    killed_pids = []
    
    for conn in psutil.net_connections(kind='inet'):
        if conn.laddr.port == port and conn.status == psutil.CONN_LISTEN:
            pid = conn.pid
            if pid:
                try:
                    proc = psutil.Process(pid)
                    print(f"[KILL] Found process {pid} on port {port}")
                    
                    # Kill the process tree
                    for child in proc.children(recursive=True):
                        child.kill()
                    proc.kill()
                    killed_pids.append(pid)
                    print(f"[KILL] ✅ Killed process {pid} on port {port}")
                except (psutil.NoSuchProcess, psutil.AccessDenied) as e:
                    print(f"[KILL] ⚠️  Could not kill process {pid}: {e}")
    
    return killed_pids


def main():
    """Main function to kill and restart debug.py"""
    script_dir = Path(__file__).parent
    debug_script = script_dir / "debug.py"
    port = 8006  # Port used by debug.py
    
    print("=" * 60)
    print("Restarting Service Dashboard (debug.py)")
    print("=" * 60)
    print()
    
    # Step 1: Kill processes by script name
    print("[STEP 1] Killing existing debug.py processes...")
    killed_by_name = kill_processes_by_name("debug.py")
    
    # Step 2: Kill processes by port (in case script name didn't match)
    print()
    print(f"[STEP 2] Killing processes on port {port}...")
    killed_by_port = kill_processes_by_port(port)
    
    # Wait for processes to fully terminate
    if killed_by_name or killed_by_port:
        print()
        print("[WAIT] Waiting 2 seconds for processes to terminate...")
        time.sleep(2)
    
    # Step 3: Start debug.py
    print()
    print("[STEP 3] Starting debug.py...")
    print()
    
    # Check for virtual environment
    venv_python = script_dir / ".venv13" / "Scripts" / "python.exe"
    if venv_python.exists():
        python_exe = str(venv_python)
        print(f"[INFO] Using virtual environment: {python_exe}")
    else:
        python_exe = sys.executable
        print(f"[INFO] Using system Python: {python_exe}")
    
    # Change to script directory
    os.chdir(script_dir)
    
    # Start the process
    try:
        subprocess.Popen(
            [python_exe, str(debug_script)],
            cwd=str(script_dir),
            creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == 'win32' else 0
        )
        print(f"[SUCCESS] ✅ Started debug.py in new window")
        print(f"[INFO] Service Dashboard should be available at http://127.0.0.1:{port}")
    except Exception as e:
        print(f"[ERROR] ❌ Failed to start debug.py: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
