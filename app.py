import subprocess
import time
import os
import sys
import signal
import threading
import socket
import psutil
import requests

# =================================================================
# HERCARE+ MASTER IGNITION (app.py) - CLEAN SWEEP v3.5
# =================================================================

class Color:
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    RESET = '\033[0m'

SERVICES = [
    {
        "name": "MAIN DASHBOARD",
        "path": "exercises/PCOS",
        "command": "node server.js",
        "port": 3000,
        "color": Color.CYAN,
        "health_path": "/health"
    },
    {
        "name": "EXERCISE ENGINE",
        "path": "exercises/Zmodel",
        "command": "python app.py",
        "port": 5000,
        "color": Color.GREEN,
        "health_path": "/health"
    },
    {
        "name": "LAB SCANNER",
        "path": "exercises/lab_scanner",
        "command": "python app.py",
        "port": 5001,
        "color": Color.YELLOW,
        "health_path": "/health"
    },
    {
        "name": "YOGA AI",
        "path": "exercises/yoga",
        "command": "python app.py",
        "port": 5002,
        "color": Color.BOLD,
        "health_path": "/health"
    },
    {
        "name": "ULTRASOUND API",
        "path": "exercises/Ultrasoundmodelfinal",
        "command": "python app.py",
        "port": 5003,
        "color": Color.RED,
        "health_path": "/health"
    },
    {
        "name": "NOREPORT API",
        "path": "exercises/Noreport",
        "command": "python app.py",
        "port": 5004,
        "color": Color.YELLOW,
        "health_path": "/health"
    },
    {
        "name": "MLFLOW DASHBOARD",
        "path": "exercises/Ultrasoundmodelfinal",
        "command": "python -m mlflow ui --port 5005",
        "port": 5005,
        "color": Color.CYAN,
        "health_path": "/"
    }
]

processes = {} # name -> {process, restart_count}

def force_clear_ports():
    """Aggressively kills any process holding our target ports."""
    print(f"{Color.YELLOW}[CLEAN SWEEP] Checking for zombie processes on ports 3000, 5000-5005...{Color.RESET}")
    ports_to_clear = [3000, 5000, 5001, 5002, 5003, 5004, 5005]
    
    for port in ports_to_clear:
        try:
            # Use netstat to find PID
            output = subprocess.check_output(f'netstat -ano | findstr :{port}', shell=True).decode()
            for line in output.splitlines():
                if f":{port}" in line and "LISTENING" in line:
                    pid = line.strip().split()[-1]
                    if pid != '0':
                        print(f"{Color.RED}[SWEEP] Killing zombie process PID {pid} on port {port}...{Color.RESET}")
                        subprocess.run(f'taskkill /F /PID {pid}', shell=True, capture_output=True)
        except subprocess.CalledProcessError:
            pass # No process found on this port

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def log_streamer(pipe, name, color):
    try:
        for line in iter(pipe.readline, ''):
            if line:
                print(f"{color}[{name}]{Color.RESET} {line.strip()}")
    except:
        pass

def kill_process_tree(pid):
    try:
        parent = psutil.Process(pid)
        for child in parent.children(recursive=True):
            child.kill()
        parent.kill()
    except:
        pass

def signal_handler(sig, frame):
    print(f"\n\n{Color.YELLOW}{'='*60}")
    print(f" >>> INITIATING FULL SYSTEM SHUTDOWN... <<<")
    print(f"{'='*60}{Color.RESET}")
    for name, data in processes.items():
        p = data['process']
        print(f"Stopping {name}...")
        kill_process_tree(p.pid)
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

def launch_service(service):
    name = service['name']
    path = service['path']
    cmd = service['command']
    port = service['port']
    color = service['color']

    full_cwd = os.path.join(os.path.dirname(os.path.realpath(__file__)), path)
    if not os.path.exists(full_cwd):
        print(f"{Color.RED}[ERROR] Directory not found: {full_cwd}{Color.RESET}")
        return

    # Check for Lab Scanner venv
    if ".venv" in cmd and not os.path.exists(os.path.join(full_cwd, ".venv")):
        cmd = "python app.py"

    print(f"{color}[STARTING] {name} on port {port}...{Color.RESET}")
    
    try:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        
        p = subprocess.Popen(
            cmd,
            cwd=full_cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=True,
            text=True,
            encoding='utf-8',
            bufsize=1,
            env=env
        )
        
        if name not in processes:
            processes[name] = {'process': p, 'restart_count': 0, 'service_def': service}
        else:
            processes[name]['process'] = p
            processes[name]['restart_count'] += 1
        
        threading.Thread(target=log_streamer, args=(p.stdout, name, color), daemon=True).start()
        threading.Thread(target=log_streamer, args=(p.stderr, name, color), daemon=True).start()
        
    except Exception as e:
        print(f"{Color.RED}[CRITICAL] Failed to spawn {name}: {e}{Color.RESET}")

def check_health(service):
    try:
        url = f"http://localhost:{service['port']}{service['health_path']}"
        resp = requests.get(url, timeout=1)
        return resp.status_code == 200
    except:
        return False

def main():
    print(f"\n{Color.CYAN}{'='*60}")
    print(f" >>> HERCARE+ CENTRAL IGNITION SYSTEM (v3.5) <<<")
    print(f" >>> CLEAN SWEEP & WATCHDOG ACTIVE <<<")
    print(f"{'='*60}{Color.RESET}\n")

    # 1. Clean Sweep
    force_clear_ports()
    time.sleep(1)

    # 2. Launch
    for service in SERVICES:
        launch_service(service)
        
        # Staggered launch with immediate health verify
        print(f"Waiting for {service['name']} to initialize...")
        for _ in range(15): # Wait up to 15s
            if check_health(service):
                print(f"{Color.GREEN}[ONLINE] {service['name']} is healthy.{Color.RESET}")
                break
            time.sleep(1)
        else:
            print(f"{Color.YELLOW}[TIMEOUT] {service['name']} taking a long time to start. Moving on...{Color.RESET}")

    print(f"\n{Color.GREEN}{'='*60}")
    print(f" >>> SYSTEM ENERGIZED - MONITORING STARTED <<<")
    print(f" > Dashboard: http://localhost:3000")
    print(f"{'='*60}{Color.RESET}\n")

    while True:
        try:
            for name, data in list(processes.items()):
                p = data['process']
                if p.poll() is not None:
                    print(f"\n{Color.RED}!!! {name} STOPPED. RESTARTING... !!!{Color.RESET}")
                    launch_service(data['service_def'])
            time.sleep(2)
        except KeyboardInterrupt:
            signal_handler(None, None)

if __name__ == "__main__":
    main()
