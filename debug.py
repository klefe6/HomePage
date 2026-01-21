"""
Purpose: Service Dashboard with real-time monitoring and control
Author: Kevin Lefebvre
Last Updated: 2026-01-19

Displays service status and provides Kill/Launch controls per service.
Uses shared utilities for robust process management with PID tracking.
"""

import os
import json
import logging
import subprocess
import socket
import sys
import threading
import time
from typing import Tuple, List, Optional
from datetime import datetime
from pathlib import Path
import requests
from flask import Flask, render_template, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge


def _is_port_available(host: str, port: int) -> bool:
    """Fallback function to check if a port is available."""
    try:
        with socket.create_connection((host, port), timeout=1):
            return False  # Port is in use
    except (socket.error, ConnectionRefusedError):
        return True  # Port is available

# Import shared utilities from Manager
sys.path.insert(0, str(Path(__file__).parent.parent / "Manager"))
try:
    from service_launcher_utils import (  # type: ignore
        kill_process_by_port_robust,
        launch_bat_file,
        is_port_listening,
        get_pid_by_port
    )
    UTILS_AVAILABLE = True
except ImportError:
    UTILS_AVAILABLE = False
    logging.warning("Could not import service_launcher_utils - Kill/Launch functionality may be limited")

app = Flask(__name__, template_folder=os.path.join(os.path.dirname(__file__), 'templates'))

# Limit request body size to prevent MemoryError (default is 10MB, reduce to 1MB)
app.config['MAX_CONTENT_LENGTH'] = 1 * 1024 * 1024  # 1 MB

# Create logs directory if it doesn't exist
logs_dir = os.path.join(os.path.dirname(__file__), "logs")
try:
    os.makedirs(logs_dir, exist_ok=True)
    # Test if directory is writable
    test_file = os.path.join(logs_dir, "test_write.tmp")
    with open(test_file, 'w') as f:
        f.write("test")
    os.remove(test_file)
    
    # If we got here, directory is writable - set up file logging
    logging.basicConfig(
        filename=os.path.join(logs_dir, "web_app.log"),
        level=logging.DEBUG,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )
except (PermissionError, OSError) as e:
    # Fall back to console-only logging if we can't write to the logs directory
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler()]
    )
    logging.warning(f"Could not set up file logging in {logs_dir}: {e}. Using console logging only.")

# -------------------------------------------------------------------
# Websites to monitor
# -------------------------------------------------------------------
BASE_DIR = r"C:\Program Files\Coding Projects"
PIDS_DIR = os.path.join(os.path.dirname(__file__), "pids")

# Create pids directory if it doesn't exist
os.makedirs(PIDS_DIR, exist_ok=True)

# Map service names to their folder paths (full path for reference, display will be shortened)
SERVICE_FOLDERS = {
    "Homepage": BASE_DIR + r"\HomePage",
    "Database Filtering System": BASE_DIR + r"\TWIFO_Sharing",
    "Filtered Articles": BASE_DIR + r"\TWIFO_Sharing",
    "TKP Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "Y&Q Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "TGM Tearsheet": BASE_DIR + r"\Tearsheet Generator",
    "Compare Tearsheets": BASE_DIR + r"\Tearsheet Generator",
    "Gold Maker": BASE_DIR + r"\Tearsheet Generator",
    # "Price Dashboard": BASE_DIR + r"\Price Dashboard",
    "QuantLab Monitor": BASE_DIR + r"\QuantLab",
    "Sector RRG": BASE_DIR + r"\Sector",
    "ES Options": BASE_DIR + r"\ES Historical Data",
    "ES Historical Data": BASE_DIR + r"\ES Historical Data",
    "Almanac": BASE_DIR + r"\Almanac Futures",
    "Strategy Optimizer": BASE_DIR + r"\StrategyOptimizer",
    "Sector Ratio": BASE_DIR + r"\GSR",
    "Agent Control Center": BASE_DIR + r"\Agent Control Center",
    # Docker services: point to ROOT where docker-compose.yml lives, not frontend subfolder
    "Trading Video Library": BASE_DIR + r"\Trading Video Library",
    "Summary Engine": BASE_DIR + r"\SummaryEngine",
    "VizLab": BASE_DIR + r"\VizLab",
}

# Explicit docker-compose.yml paths (absolute) for Docker services
DOCKER_COMPOSE_FILES = {
    "Trading Video Library": BASE_DIR + r"\Trading Video Library\docker-compose.yml",
    "Summary Engine": BASE_DIR + r"\SummaryEngine\docker-compose.yml",
}

# Map service names to their .bat files for starting services
SERVICE_BAT_FILES = {
    "Homepage": BASE_DIR + r"\HomePage\reboot_homepage.bat",
    "Database Filtering System": BASE_DIR + r"\TWIFO_Sharing\reboot_import_dropbox.bat",
    "Filtered Articles": BASE_DIR + r"\TWIFO_Sharing\reboot_twifo.bat",
    "TKP Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_tkp_ts.bat",
    "Y&Q Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_yq_ts.bat",
    "TGM Tearsheet": BASE_DIR + r"\Tearsheet Generator\reboot_gold_maker.bat",  # Same as Gold Maker
    "Compare Tearsheets": BASE_DIR + r"\Tearsheet Generator\run_tsgen.bat",  # TS Generator
    "Gold Maker": BASE_DIR + r"\Tearsheet Generator\reboot_gold_maker.bat",
    # "Price Dashboard": BASE_DIR + r"\Price Dashboard\reboot_dashboard.bat",
    "QuantLab Monitor": BASE_DIR + r"\QuantLab\reboot_dashboard.bat",
    "Sector RRG": BASE_DIR + r"\Sector\reboot_app_rrg.bat",
    "ES Options": BASE_DIR + r"\ES Historical Data\reboot_es_historical_data.bat",
    "ES Historical Data": BASE_DIR + r"\ES Historical Data\reboot_es_historical_data.bat",
    "Almanac": BASE_DIR + r"\Almanac Futures\reboot_almanac.bat",
    "Strategy Optimizer": BASE_DIR + r"\StrategyOptimizer\reboot_strategy_optimizer.bat",
    "Sector Ratio": BASE_DIR + r"\GSR\reboot_gsr.bat",
    "Agent Control Center": BASE_DIR + r"\Agent Control Center\start_server.bat",
    "Trading Video Library": BASE_DIR + r"\Trading Video Library\start_docker.bat",
    "Summary Engine": BASE_DIR + r"\SummaryEngine\start_docker.bat",
    "VizLab": BASE_DIR + r"\VizLab\reboot_vizlab.bat",
}

# Map service names to their ports for killing processes
SERVICE_PORTS = {
    "Homepage": 8005,
    "Database Filtering System": 8001,
    "Filtered Articles": 8065,
    "TKP Tearsheet": 8076,
    "Y&Q Tearsheet": 8071,
    "TGM Tearsheet": 8075,
    "Compare Tearsheets": 8077,
    "Gold Maker": 8075,
    # "Price Dashboard": 8002,
    "QuantLab Monitor": 8501,
    "Sector RRG": 8003,
    "ES Options": 8081,
    "ES Historical Data": 8081,
    "Almanac": 8072,
    "Strategy Optimizer": 8004,
    "Sector Ratio": 8080,
    "Agent Control Center": 8007,
    "Trading Video Library": 3003,
    "Summary Engine": 3001,
    "VizLab": 8011,
}

# Services listed in strict alphabetical order by name
sites = [
    {"name": "Agent Control Center",        "url": "https://agents.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8007", "description": "AI agent management and control interface"},
    {"name": "Almanac",                     "url": "https://almanac.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8072", "description": "Trading almanac with historical market patterns"},
    {"name": "Compare Tearsheets",          "url": "https://compare-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8077", "description": "Compare multiple tearsheets side by side"},
    {"name": "Database Filtering System",   "url": "https://filemanager.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8001", "description": "Streamlit app for filtering and managing database files"},
    {"name": "ES Options",                  "url": "https://options.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8081", "description": "ES options data and analysis dashboard"},
    {"name": "Filtered Articles",           "url": "https://internal.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8065", "description": "Internal article sharing and filtering system"},
    {"name": "Homepage",                    "url": "https://home.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8005", "description": "Main homepage dashboard with service links"},
    # {"name": "Price Dashboard",             "url": "https://p.fast-ticker.com", "localhost_url": "http://127.0.0.1:8002", "description": "Real-time price dashboard with market data visualization"},
    {"name": "QuantLab Monitor",            "url": "https://quantlab.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8501", "description": "QuantLab monitoring dashboard for trading strategies"},
    {"name": "Sector RRG",                  "url": "https://sector.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8003", "description": "Sector relative strength and rotation analysis"},
    {"name": "Sector Ratio",                "url": "https://secratio.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8080", "description": "Sector ratio service for market data processing"},
    {"name": "Strategy Optimizer",          "url": "https://optimizer.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8004", "description": "Strategy optimization and backtesting tool"},
    {"name": "Summary Engine",              "url": "https://summary.hcresearch.ltd", "localhost_url": "http://127.0.0.1:3001", "description": "Automated content summarization and analysis engine"},
    {"name": "TGM Tearsheet",               "url": "https://tgm-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8075", "description": "TGM trading tearsheet generator and viewer"},
    {"name": "TKP Tearsheet",               "url": "https://tkp-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8076", "description": "TKP trading tearsheet generator and viewer"},
    {"name": "Trading Video Library",       "url": "https://trading-video-library.hcresearch.ltd", "localhost_url": "http://127.0.0.1:3003", "description": "Trading video library with upload and management features"},
    {"name": "VizLab",                      "url": "https://vizlab.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8011", "description": "3D quantitative data visualization platform"},
    {"name": "Y&Q Tearsheet",               "url": "https://yq-ts.hcresearch.ltd", "localhost_url": "http://127.0.0.1:8071", "description": "Y&Q trading tearsheet generator and viewer"},
]

def check_service_health(service_name: str, url: str, timeout: float = 5.0, retries: int = 3) -> Tuple[str, str]:
    """
    Robust health check for a service.
    
    Uses HTTP-only approach with exponential backoff for reliability.
    HTTP check is the most accurate indicator because it verifies exactly
    what the browser sees - if HTTP works, the service is Online.
    
    For Docker services, uses extended timeout and more retries since
    containers can take time to fully initialize.
    
    Returns:
        Tuple of (status: "Online"/"Offline", reason: str)
    """
    # Docker services need more time and retries
    docker_services = ["Trading Video Library", "Summary Engine"]
    is_docker = service_name in docker_services
    
    # Extended settings for Docker services
    if is_docker:
        effective_timeout = max(timeout, 10.0)
        effective_retries = max(retries, 5)
    else:
        effective_timeout = timeout
        effective_retries = retries
    
    # Use HTTP health check with exponential backoff
    status, reason = check_status_with_backoff(
        url=url,
        timeout=effective_timeout,
        max_retries=effective_retries,
        service_name=service_name
    )
    
    return (status, reason)


def check_status_with_backoff(
    url: str,
    timeout: float = 5.0,
    max_retries: int = 3,
    service_name: str = ""
) -> Tuple[str, str]:
    """
    HTTP health check with exponential backoff.
    
    Backoff pattern: 1s, 2s, 4s, 8s... (capped at 10s)
    
    Returns:
        Tuple of (status: "Online"/"Offline", reason: str)
    """
    last_error = ""
    
    for attempt in range(max_retries):
        try:
            # Exponential backoff: 1, 2, 4, 8... seconds (max 10)
            if attempt > 0:
                backoff = min(2 ** attempt, 10)
                logging.debug(f"[{service_name}] Retry {attempt}/{max_retries}, waiting {backoff}s...")
                time.sleep(backoff)
            
            # Make HTTP request
            r = requests.get(
                url,
                timeout=timeout,
                allow_redirects=True,
                stream=True  # Don't download body
            )
            r.close()
            
            if r.status_code < 400:
                logging.info(f"[{service_name}] Health check PASSED: {url} -> {r.status_code}")
                return ("Online", f"HTTP {r.status_code} OK")
            else:
                last_error = f"HTTP {r.status_code}"
                logging.debug(f"[{service_name}] HTTP error: {r.status_code}")
                
        except requests.exceptions.Timeout:
            last_error = f"Timeout after {timeout}s"
            logging.debug(f"[{service_name}] Attempt {attempt+1}: timeout")
            
        except requests.exceptions.ConnectionError as e:
            # Connection refused - service not listening
            last_error = "Connection refused"
            logging.debug(f"[{service_name}] Attempt {attempt+1}: connection refused")
            
        except Exception as e:
            last_error = str(e)[:100]
            logging.warning(f"[{service_name}] Attempt {attempt+1}: {e}")
    
    logging.info(f"[{service_name}] Health check FAILED after {max_retries} attempts: {last_error}")
    return ("Offline", f"HTTP check failed: {last_error}")


def check_status(url: str, timeout: float = 5.0, retries: int = 2) -> str:
    """
    Simple HTTP status check (legacy function for backward compatibility).
    
    For robust health checks with backoff, use check_status_with_backoff() instead.
    """
    status, _ = check_status_with_backoff(url, timeout, retries, service_name="")
    return status


def get_service_key(service_name: str) -> str:
    """
    Convert service name to a stable key for PID file naming.
    
    Examples:
        "Agent Control Center" -> "agent_control_center"
        "Price Dashboard" -> "price_dashboard"
    """
    return service_name.lower().replace(" ", "_").replace("-", "_")


def save_pid(service_name: str, pid: int) -> bool:
    """
    Save a service's PID to a file for tracking.
    
    Args:
        service_name: Name of the service
        pid: Process ID to save
        
    Returns:
        True if saved successfully, False otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        with open(pid_file, 'w') as f:
            f.write(str(pid))
        
        logging.info(f"Saved PID {pid} for {service_name} to {pid_file}")
        return True
    except Exception as e:
        logging.error(f"Failed to save PID for {service_name}: {e}")
        return False


def load_pid(service_name: str) -> Optional[int]:
    """
    Load a service's PID from file.
    
    Args:
        service_name: Name of the service
        
    Returns:
        PID if found, None otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        if not os.path.exists(pid_file):
            return None
        
        with open(pid_file, 'r') as f:
            pid_str = f.read().strip()
            if pid_str.isdigit():
                pid = int(pid_str)
                logging.debug(f"Loaded PID {pid} for {service_name}")
                return pid
        
        return None
    except Exception as e:
        logging.error(f"Failed to load PID for {service_name}: {e}")
        return None


def delete_pid(service_name: str) -> bool:
    """
    Delete a service's PID file.
    
    Args:
        service_name: Name of the service
        
    Returns:
        True if deleted successfully, False otherwise
    """
    try:
        service_key = get_service_key(service_name)
        pid_file = os.path.join(PIDS_DIR, f"{service_key}.pid")
        
        if os.path.exists(pid_file):
            os.remove(pid_file)
            logging.info(f"Deleted PID file for {service_name}")
            return True
        return False
    except Exception as e:
        logging.error(f"Failed to delete PID file for {service_name}: {e}")
        return False


def get_folder_display(full_path: str) -> str:
    r"""Convert full path to display format: 'Coding Projects\Folder Name'"""
    if not full_path:
        return ""
    # Extract everything after "Coding Projects"
    if "Coding Projects" in full_path:
        parts = full_path.split("Coding Projects", 1)
        if len(parts) > 1:
            # Remove leading backslash and return
            return "Coding Projects" + parts[1].replace("\\", "\\")
    return full_path

@app.route('/')
def index():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    table_data = []
    for idx, site in enumerate(sites):
        # Use localhost_url for status check if available (for local development)
        # Otherwise use the main URL (Cloudflare domain)
        status_url = site.get('localhost_url') or site['url']
        full_folder_path = SERVICE_FOLDERS.get(site['name'], '')
        folder_display = get_folder_display(full_folder_path)
        table_data.append({
          'bat_index': idx,
          'name':      site['name'],
          'url':       site['url'],
          'localhost_url': site.get('localhost_url', ''),  # Empty string if not present
          'folder_path': full_folder_path,  # Full path for reference
          'folder_display': folder_display,  # Display format
          'description': site.get('description', ''),  # Service description
          'status':    check_status(status_url),
          'since':     now
        })

    # build the JS-safe JSON string - use localhost_url for checking if available
    sites_config = []
    for row in table_data:
        check_url = row['localhost_url'] if row['localhost_url'] else row['url']
        sites_config.append({'index': row['bat_index'], 'url': check_url})
    sites_config_json = json.dumps(sites_config)

    return render_template(
      'index.html',
      sites=table_data,
      sites_config=sites_config_json    # <- pass it here
    )

@app.route('/check_site/<int:idx>')
def check_site(idx):
    if not (0 <= idx < len(sites)):
        return jsonify({'bat_index': idx, 'status': 'Offline', 'reason': 'Invalid index'})
    # Use localhost_url for status check if available (for local development)
    site = sites[idx]
    service_name = site['name']
    status_url = site.get('localhost_url') or site['url']
    
    # Use robust health check
    status, reason = check_service_health(service_name, status_url)
    
    return jsonify({
        'bat_index': idx,
        'status': status,
        'reason': reason
    })


@app.route('/debug_health/<int:idx>')
def debug_health(idx):
    """
    Diagnostic endpoint to debug health check issues.
    
    Returns detailed information about health check process.
    """
    if not (0 <= idx < len(sites)):
        return jsonify({'error': 'Invalid index'}), 400
    
    site = sites[idx]
    service_name = site['name']
    status_url = site.get('localhost_url') or site['url']
    
    result = {
        'service_name': service_name,
        'status_url': status_url,
        'service_folder': SERVICE_FOLDERS.get(service_name, 'NOT FOUND'),
        'bat_file': SERVICE_BAT_FILES.get(service_name, 'NOT FOUND'),
        'port': SERVICE_PORTS.get(service_name, 'NOT FOUND'),
        'compose_file': DOCKER_COMPOSE_FILES.get(service_name, 'N/A'),
        'is_docker_service': service_name in ["Trading Video Library", "Summary Engine"],
    }
    
    # Check if paths exist
    result['folder_exists'] = os.path.exists(result['service_folder']) if result['service_folder'] != 'NOT FOUND' else False
    result['bat_exists'] = os.path.exists(result['bat_file']) if result['bat_file'] != 'NOT FOUND' else False
    if result['compose_file'] != 'N/A':
        result['compose_exists'] = os.path.exists(result['compose_file'])
    
    # Run health check
    status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
    result['health_status'] = status
    result['health_reason'] = reason
    
    # For Docker services, also check docker compose status
    if result['is_docker_service'] and result.get('compose_exists', False):
        try:
            compose_file = DOCKER_COMPOSE_FILES.get(service_name)
            docker_result = subprocess.run(
                ["docker", "compose", "-f", compose_file, "ps", "--format", "json"],
                capture_output=True,
                text=True,
                timeout=15
            )
            result['docker_exit_code'] = docker_result.returncode
            result['docker_stdout'] = docker_result.stdout[:1000] if docker_result.stdout else ''
            result['docker_stderr'] = docker_result.stderr[:500] if docker_result.stderr else ''
            
            # Parse containers
            try:
                containers = json.loads(docker_result.stdout) if docker_result.stdout.strip() else []
                if not isinstance(containers, list):
                    containers = [containers]
                result['docker_containers'] = [
                    {'name': c.get('Name', 'unknown'), 'state': c.get('State', 'unknown')}
                    for c in containers
                ]
            except json.JSONDecodeError:
                result['docker_containers'] = 'JSON parse error'
        except subprocess.TimeoutExpired:
            result['docker_error'] = 'Command timed out'
        except FileNotFoundError:
            result['docker_error'] = 'docker command not found in PATH'
        except Exception as e:
            result['docker_error'] = str(e)
    
    return jsonify(result)


def kill_process_by_port(port: int) -> Tuple[bool, List[int]]:
    """
    Kill process running on a specific port.
    Uses shared utility function for robustness.
    
    Returns:
        Tuple of (success: bool, killed_pids: List[int])
    """
    if UTILS_AVAILABLE:
        # Use shared utility function (kills process tree, more robust)
        return kill_process_by_port_robust(port)
    else:
        # Fallback implementation
        try:
            result = subprocess.run(
                f'netstat -ano | findstr :{port}',
                capture_output=True,
                text=True,
                shell=True,
                timeout=5
            )
            
            lines = result.stdout.strip().split('\n')
            pids = set()
            
            for line in lines:
                if f':{port}' in line and ('LISTENING' in line or 'ESTABLISHED' in line):
                    parts = line.split()
                    if len(parts) >= 5:
                        try:
                            pid_str = parts[-1].strip()
                            if pid_str.isdigit():
                                pids.add(int(pid_str))
                        except (ValueError, IndexError):
                            pass
            
            killed_pids = []
            for pid in pids:
                try:
                    subprocess.run(
                        f'taskkill /F /T /PID {pid}',
                        capture_output=True,
                        shell=True,
                        timeout=5
                    )
                    killed_pids.append(pid)
                    logging.info(f"Killed process tree for PID {pid} on port {port}")
                except Exception as e:
                    logging.warning(f"Failed to kill PID {pid}: {e}")
            
            return len(killed_pids) > 0, killed_pids
        except Exception as e:
            logging.error(f"Error killing process on port {port}: {e}")
            return False, []


@app.route('/kill_service/<int:idx>', methods=['POST'])
def kill_service(idx):
    """
    Kill a service by its index.
    
    Uses PID-first approach:
    1. Try to kill by saved PID (process tree)
    2. Fall back to killing by port if no PID file exists
    3. Treat "nothing to kill" as success (already offline)
    """
    try:
        if not (0 <= idx < len(sites)):
            return jsonify({'success': False, 'error': 'Invalid service index'}), 400
        
        service_name = sites[idx]['name']
        port = SERVICE_PORTS.get(service_name)
        
        if not port:
            return jsonify({'success': False, 'error': f'No port configured for {service_name}'}), 400
        
        logging.info(f"Kill request for {service_name} on port {port}")
        
        killed_pids = []
        kill_method = None
        
        # STEP 1: Try PID-based kill first (most reliable)
        saved_pid = load_pid(service_name)
        if saved_pid:
            logging.info(f"  Found saved PID: {saved_pid}")
            kill_method = "PID-based"
            
            # Check if process is still running
            try:
                result = subprocess.run(
                    f'tasklist /FI "PID eq {saved_pid}" /NH',
                    capture_output=True,
                    text=True,
                    shell=True,
                    timeout=5
                )
                
                if str(saved_pid) in result.stdout:
                    # Process exists, kill it
                    if UTILS_AVAILABLE:
                        from service_launcher_utils import kill_process_tree
                        if kill_process_tree(saved_pid):
                            killed_pids.append(saved_pid)
                            logging.info(f"Killed process tree for PID {saved_pid}")
                    else:
                        subprocess.run(
                            f'taskkill /F /T /PID {saved_pid}',
                            capture_output=True,
                            shell=True,
                            timeout=5
                        )
                        killed_pids.append(saved_pid)
                        logging.info(f"Killed PID {saved_pid}")
                else:
                    logging.info(f"  PID {saved_pid} no longer running")
            except Exception as e:
                logging.warning(f"Error killing PID {saved_pid}: {e}")
            
            # Delete PID file
            delete_pid(service_name)
        
        # STEP 2: Fall back to port-based kill if no PID or PID kill failed
        if not killed_pids:
            logging.info(f"  Attempting port-based kill on port {port}")
            kill_method = "port-based"
            success, port_killed_pids = kill_process_by_port(port)
            killed_pids.extend(port_killed_pids)
        
        # STEP 3: Check if anything was killed or if service is already offline
        if killed_pids:
            logging.info(f"Successfully killed {service_name} ({kill_method}) - PIDs: {killed_pids}")
            return jsonify({
                'success': True,
                'message': f'Killed {service_name}',
                'killed_pids': killed_pids,
                'method': kill_method
            })
        else:
            # Nothing to kill - service is already offline
            logging.info(f"{service_name} is already offline (no processes found)")
            return jsonify({
                'success': True,
                'already_offline': True,
                'message': f'{service_name} is already offline',
                'killed_pids': []
            })
    
    except Exception as e:
        logging.error(f"Error in kill_service for index {idx}: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': f'Internal error: {str(e)}'
        }), 500


@app.route('/start_service/<int:idx>', methods=['POST'])
def start_service(idx):
    """
    Start a service by running its .bat file.
    
    Uses shared utility function for robust launching with proper PID tracking.
    """
    if not (0 <= idx < len(sites)):
        return jsonify({'success': False, 'error': 'Invalid service index'}), 400
    
    service_name = sites[idx]['name']
    bat_file = SERVICE_BAT_FILES.get(service_name)
    port = SERVICE_PORTS.get(service_name)
    
    if not bat_file:
        return jsonify({'success': False, 'error': f'No .bat file configured for {service_name}'}), 404
    
    if not os.path.exists(bat_file):
        return jsonify({'success': False, 'error': f'.bat file not found: {bat_file}'}), 404
    
    # Check if port is already in use
    if port:
        port_in_use = is_port_listening("127.0.0.1", port) if UTILS_AVAILABLE else (not _is_port_available("127.0.0.1", port))
    else:
        port_in_use = False
    
    if port_in_use:
        pids = get_pid_by_port(port) if UTILS_AVAILABLE else []
        logging.warning(f"Port {port} already in use by PIDs: {pids}")
        return jsonify({
            'success': False,
            'error': f'{service_name} port {port} is already in use. Kill the service first.',
            'pids': pids
        }), 409
    
    try:
        logging.info(f"Start request for {service_name} using {bat_file}")
        
        # Determine wait time for Docker services
        is_docker_service = service_name in ["Trading Video Library", "Summary Engine"]
        wait_time = 30 if is_docker_service else 5
        
        if UTILS_AVAILABLE:
            # Use shared utility for robust launching
            process = launch_bat_file(bat_file, service_name)
            if process:
                pid = process.pid
                logging.info(f"Successfully started {service_name} (PID: {pid})")
                
                # Save PID for reliable kill later
                save_pid(service_name, pid)
                
                # Wait for service to start and verify health
                logging.info(f"Waiting {wait_time}s for {service_name} to start...")
                time.sleep(wait_time)
                
                # Verify service is actually running
                status_url = sites[idx].get('localhost_url') or sites[idx]['url']
                status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
                
                return jsonify({
                    'success': True,
                    'message': f'Started {service_name}',
                    'pid': pid,
                    'status': status,
                    'reason': reason,
                    'wait_time': wait_time
                })
            else:
                return jsonify({
                    'success': False,
                    'error': f'Failed to launch {service_name}'
                }), 500
        else:
            # Fallback implementation (no PID tracking)
            bat_dir = os.path.dirname(bat_file)
            bat_filename = os.path.basename(bat_file)
            
            cmd = f'start "{service_name}" cmd /k "cd /d "{bat_dir}" && {bat_filename}"'
            
            process = subprocess.Popen(cmd, shell=True)
            
            logging.info(f"Started {service_name} using {bat_file}")
            
            # Wait and verify for fallback too
            time.sleep(wait_time)
            status_url = sites[idx].get('localhost_url') or sites[idx]['url']
            status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
            
            return jsonify({
                'success': True,
                'message': f'Started {service_name}',
                'pid': None,
                'status': status,
                'reason': reason,
                'wait_time': wait_time
            })
            
    except Exception as e:
        logging.error(f"Error starting {service_name}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/get_service_pids/<int:idx>')
def get_service_pids(idx):
    """
    Get PIDs for a service based on its port.
    
    Returns:
        JSON with PIDs and port status
    """
    if not (0 <= idx < len(sites)):
        return jsonify({'success': False, 'error': 'Invalid service index'}), 400
    
    service_name = sites[idx]['name']
    port = SERVICE_PORTS.get(service_name)
    
    if not port:
        return jsonify({'success': False, 'error': 'No port configured'}), 400
    
    if UTILS_AVAILABLE:
        pids = get_pid_by_port(port)
        listening = is_port_listening("127.0.0.1", port)
    else:
        pids = []
        listening = False
    
    return jsonify({
        'success': True,
        'service': service_name,
        'port': port,
        'pids': pids,
        'listening': listening,
        'running': len(pids) > 0
    })


@app.route('/open_folder/<int:idx>', methods=['POST'])
def open_folder(idx):
    """
    Open the service's folder in Windows File Explorer.
    
    Returns:
        JSON with success status
    """
    if not (0 <= idx < len(sites)):
        return jsonify({'success': False, 'error': 'Invalid service index'}), 400
    
    service_name = sites[idx]['name']
    folder_path = SERVICE_FOLDERS.get(service_name, '')
    
    if not folder_path:
        return jsonify({'success': False, 'error': f'No folder path configured for {service_name}'}), 404
    
    if not os.path.exists(folder_path):
        return jsonify({'success': False, 'error': f'Folder does not exist: {folder_path}'}), 404
    
    try:
        # Use explorer.exe to open the folder on Windows
        subprocess.Popen(['explorer.exe', folder_path], shell=False)
        logging.info(f"Opened folder for {service_name}: {folder_path}")
        return jsonify({
            'success': True,
            'message': f'Opened folder for {service_name}',
            'path': folder_path
        })
    except Exception as e:
        logging.error(f"Error opening folder for {service_name}: {e}", exc_info=True)
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/get_folder_path/<int:idx>')
def get_folder_path(idx):
    """
    Get the full folder path for a service.
    
    Returns:
        JSON with the folder path
    """
    if not (0 <= idx < len(sites)):
        return jsonify({'success': False, 'error': 'Invalid service index'}), 400
    
    service_name = sites[idx]['name']
    folder_path = SERVICE_FOLDERS.get(service_name, '')
    
    if not folder_path:
        return jsonify({'success': False, 'error': f'No folder path configured for {service_name}'}), 404
    
    return jsonify({
        'success': True,
        'service': service_name,
        'path': folder_path
    })


@app.route('/reboot_service/<int:idx>', methods=['POST'])
def reboot_service(idx):
    """
    Reboot a service: kill it, then start it.
    
    Uses PID-based kill for reliability.
    Returns:
        JSON with reboot status
    """
    try:
        if not (0 <= idx < len(sites)):
            return jsonify({'success': False, 'error': 'Invalid service index'}), 400
        
        service_name = sites[idx]['name']
        port = SERVICE_PORTS.get(service_name)
        bat_file = SERVICE_BAT_FILES.get(service_name)
        
        logging.info(f"Reboot request for {service_name}")
        
        # Determine wait time for Docker services
        is_docker_service = service_name in ["Trading Video Library", "Summary Engine"]
        wait_time = 30 if is_docker_service else 5
        
        # STEP 1: Kill the service (PID-first, then port-based)
        killed_pids = []
        
        # Try PID-based kill
        saved_pid = load_pid(service_name)
        if saved_pid:
            try:
                result = subprocess.run(
                    f'tasklist /FI "PID eq {saved_pid}" /NH',
                    capture_output=True,
                    text=True,
                    shell=True,
                    timeout=5
                )
                
                if str(saved_pid) in result.stdout:
                    if UTILS_AVAILABLE:
                        from service_launcher_utils import kill_process_tree
                        if kill_process_tree(saved_pid):
                            killed_pids.append(saved_pid)
                    else:
                        subprocess.run(f'taskkill /F /T /PID {saved_pid}', shell=True, timeout=5)
                        killed_pids.append(saved_pid)
            except Exception as e:
                logging.warning(f"Error killing PID {saved_pid}: {e}")
            
            delete_pid(service_name)
        
        # Fall back to port-based kill if needed
        if not killed_pids and port:
            success, port_pids = kill_process_by_port(port)
            killed_pids.extend(port_pids)
        
        # For Docker services, also stop containers using absolute path to compose file
        if is_docker_service:
            try:
                compose_file = DOCKER_COMPOSE_FILES.get(service_name, '')
                if compose_file and os.path.exists(compose_file):
                    logging.info(f"Stopping Docker containers for {service_name} using {compose_file}")
                    result = subprocess.run(
                        ["docker", "compose", "-f", compose_file, "down"],
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    if result.returncode != 0:
                        logging.warning(f"Docker compose down stderr: {result.stderr}")
                    time.sleep(3)
                else:
                    logging.warning(f"Docker compose file not found: {compose_file}")
            except subprocess.TimeoutExpired:
                logging.warning(f"Docker compose down timed out for {service_name}")
            except Exception as e:
                logging.warning(f"Error stopping Docker containers for {service_name}: {e}")
        
        # Wait for port to free up
        if port:
            time.sleep(2)
        
        # STEP 2: Start the service
        if not bat_file or not os.path.exists(bat_file):
            return jsonify({
                'success': False,
                'error': f'Cannot reboot: .bat file not found for {service_name}'
            }), 404
        
        if UTILS_AVAILABLE:
            process = launch_bat_file(bat_file, service_name)
            if process:
                pid = process.pid
                save_pid(service_name, pid)
                
                # Wait for service to start and verify health
                logging.info(f"Waiting {wait_time}s for {service_name} to start...")
                time.sleep(wait_time)
                
                # Verify service is actually running
                status_url = sites[idx].get('localhost_url') or sites[idx]['url']
                status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
                
                logging.info(f"Rebooted {service_name} - Killed PIDs: {killed_pids}, New PID: {pid}, Status: {status}")
                return jsonify({
                    'success': True,
                    'message': f'Rebooted {service_name}',
                    'killed_pids': killed_pids,
                    'new_pid': pid,
                    'status': status,
                    'reason': reason,
                    'wait_time': wait_time
                })
            else:
                return jsonify({
                    'success': False,
                    'error': f'Killed successfully but failed to restart {service_name}'
                }), 500
        else:
            # Fallback
            bat_dir = os.path.dirname(bat_file)
            bat_filename = os.path.basename(bat_file)
            cmd = f'start "{service_name}" cmd /k "cd /d "{bat_dir}" && {bat_filename}"'
            subprocess.Popen(cmd, shell=True)
            
            # Wait and verify
            time.sleep(wait_time)
            status_url = sites[idx].get('localhost_url') or sites[idx]['url']
            status, reason = check_service_health(service_name, status_url, timeout=10, retries=3)
            
            logging.info(f"Rebooted {service_name} - Killed PIDs: {killed_pids}, Status: {status}")
            return jsonify({
                'success': True,
                'message': f'Rebooted {service_name}',
                'killed_pids': killed_pids,
                'new_pid': None,
                'status': status,
                'reason': reason,
                'wait_time': wait_time
            })
    
    except Exception as e:
        logging.error(f"Error in reboot_service for index {idx}: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': f'Internal error: {str(e)}'
        }), 500


@app.errorhandler(RequestEntityTooLarge)
def handle_request_too_large(e):
    """Handle requests that exceed MAX_CONTENT_LENGTH."""
    logging.warning(f"Request too large from {request.remote_addr}: {e}")
    return jsonify({'error': 'Request too large'}), 413


@app.errorhandler(MemoryError)
def handle_memory_error(e):
    """Handle MemoryError exceptions."""
    logging.error(f"MemoryError from {request.remote_addr}: {e}")
    return jsonify({'error': 'Server error processing request'}), 500


@app.errorhandler(Exception)
def handle_generic_error(e):
    """Handle unexpected exceptions."""
    logging.error(f"Unexpected error from {request.remote_addr}: {e}", exc_info=True)
    return jsonify({'error': 'Internal server error'}), 500


def shutdown_server():
    """Gracefully shutdown the Flask server."""
    logging.info("Shutting down Service Dashboard server...")
    try:
        # Use werkzeug's shutdown function if available (development server)
        # This only works in the development server context
        import signal
        os.kill(os.getpid(), signal.SIGTERM)
    except (AttributeError, OSError):
        # Fallback: force exit (works in all contexts)
        logging.warning("SIGTERM not available, using os._exit")
        os._exit(0)


@app.route('/relaunch', methods=['POST'])
def relaunch():
    """
    Relaunch endpoint that gracefully shuts down the server.
    
    The external launcher script will automatically restart the process.
    """
    try:
        logging.info(f"Relaunch requested by {request.remote_addr}")
        
        # Schedule shutdown after a delay to allow response to be sent
        def delayed_shutdown():
            time.sleep(1.0)  # 1 second delay to ensure response is sent
            shutdown_server()
        
        shutdown_thread = threading.Thread(target=delayed_shutdown, daemon=True)
        shutdown_thread.start()
        
        return jsonify({
            'success': True,
            'message': 'Service Dashboard will restart in a moment. Please refresh the page.'
        })
    except Exception as e:
        logging.error(f"Error in relaunch endpoint: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=8006, debug=False, use_reloader=False)
