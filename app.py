import subprocess
import time
import os
import sys
import signal

# =================================================================
# HERCARE+ MASTER IGNITION (app.py) - STABILIZED VERSION
# =================================================================

SERVICES = [
    {
        "name": "MAIN DASHBOARD (Gateway)",
        "path": "exercises/PCOS",
        "command": "node server.js",
        "port": 3000
    },
    {
        "name": "EXERCISE ENGINE",
        "path": "exercises/Zmodel",
        "command": "python app.py",
        "port": 5000
    },
    {
        "name": "LAB SCANNER (OCR)",
        "path": "exercises/lab_scanner",
        "command": ".venv\\Scripts\\python.exe app.py",
        "port": 5001
    },
    {
        "name": "YOGA AI ENGINE",
        "path": "exercises/yoga",
        "command": "python app.py",
        "port": 5002
    },
    {
        "name": "ULTRASOUND API",
        "path": "exercises/Ultrasoundmodelfinal",
        "command": "python app.py",
        "port": 5003
    }
]

processes = []

def signal_handler(sig, frame):
    print("\n\n" + "="*50)
    print(" >>> SHUTTING DOWN ALL HERCARE+ SERVICES... <<<")
    print("="*50)
    for p in processes:
        p.terminate()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

def launch_services():
    print("\n" + "="*50)
    print(" >>> HERCARE+ CENTRAL IGNITION SYSTEM <<<")
    print("="*50 + "\n")

    for service in SERVICES:
        print(f"[LAUNCHING] {service['name']} on Port {service['port']}...")
        
        full_path = os.path.join("C:\\HerCare", service['path'])
        if not os.path.exists(full_path):
            print(f" [ERROR] Folder missing: {full_path}")
            continue

        try:
            # shell=True is crucial for Windows to find commands in PATH reliably
            p = subprocess.Popen(
                service['command'],
                cwd=full_path,
                shell=True 
            )
            processes.append(p)
            time.sleep(2) 
        except Exception as e:
            print(f" [CRITICAL ERROR] Could not trigger {service['name']}: {e}")

    print("\n" + "="*50)
    print(" >>> STARTUP COMPLETE <<<")
    print("="*50)
    print(" > Main URL: http://localhost:3000")
    print(" > Wait 10-15 seconds for AI models to initialize.")
    print(" > Press Ctrl+C to stop all services.")
    print("="*50 + "\n")

    while True:
        time.sleep(1)

if __name__ == "__main__":
    launch_services()
