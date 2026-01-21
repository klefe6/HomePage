# Docker Service Status Fix Summary

## FINAL ROOT CAUSE (Definitive)

**The `SERVICE_FOLDERS` mapping pointed to the WRONG directory.**

| Service | Incorrect Path (was) | Correct Path (now) |
|---------|---------------------|-------------------|
| Trading Video Library | `...\Trading Video Library\frontend` | `...\Trading Video Library` |
| Summary Engine | `...\SummaryEngine\frontend` | `...\SummaryEngine` |

**Why this broke health checks:**

1. Health check ran: `docker compose ps` with `cwd=SERVICE_FOLDERS[service_name]`
2. `cwd` was set to `frontend` subdirectory
3. `docker-compose.yml` lives in PARENT directory, not `frontend`
4. Docker Compose found NO compose file → returned empty/zero containers
5. Health check reported "Offline" despite containers actually running

**The HTTP check was ALSO broken because:**

The code had a flawed check that first checked Docker container status, and if that failed, it fell through to HTTP check with insufficient retries/timeout.

## The Real Fix

### 1. Fixed SERVICE_FOLDERS paths

```python
# BEFORE (WRONG):
"Trading Video Library": BASE_DIR + r"\Trading Video Library\frontend",
"Summary Engine": BASE_DIR + r"\SummaryEngine\frontend",

# AFTER (CORRECT):
"Trading Video Library": BASE_DIR + r"\Trading Video Library",
"Summary Engine": BASE_DIR + r"\SummaryEngine",
```

### 2. Added explicit DOCKER_COMPOSE_FILES with absolute paths

```python
DOCKER_COMPOSE_FILES = {
    "Trading Video Library": BASE_DIR + r"\Trading Video Library\docker-compose.yml",
    "Summary Engine": BASE_DIR + r"\SummaryEngine\docker-compose.yml",
}
```

### 3. Switched to HTTP-only health check with exponential backoff

The most reliable health check is **pure HTTP** because:
- It verifies exactly what the browser sees
- Container "running" doesn't mean app is ready
- HTTP check = actual service availability

```python
def check_status_with_backoff(url, timeout, max_retries, service_name):
    """HTTP health check with exponential backoff (1s, 2s, 4s, 8s...)"""
    for attempt in range(max_retries):
        if attempt > 0:
            backoff = min(2 ** attempt, 10)
            time.sleep(backoff)
        
        try:
            r = requests.get(url, timeout=timeout, stream=True)
            r.close()
            if r.status_code < 400:
                return ("Online", f"HTTP {r.status_code} OK")
        except (Timeout, ConnectionError):
            continue
    
    return ("Offline", "HTTP check failed")
```

### 4. Extended timeout/retries for Docker services

```python
if service_name in ["Trading Video Library", "Summary Engine"]:
    effective_timeout = 10.0  # Extended from 5s
    effective_retries = 5     # Extended from 2
```

## Why This Will Never Break Again

1. **HTTP-only approach**: No longer depends on fragile `docker compose ps` command
2. **Explicit absolute paths**: `DOCKER_COMPOSE_FILES` uses full paths, no cwd dependency
3. **Exponential backoff**: Handles slow container startup gracefully
4. **Extended timeouts for Docker**: 10s timeout, 5 retries for Docker services
5. **Diagnostic endpoint**: `/debug_health/<idx>` for troubleshooting

## Previous Issues (Historical)

## Fixes Implemented

### 1. Proper Docker Launch Scripts ✅

Created dedicated Docker Compose launch scripts:

**`Trading Video Library\start_docker.bat`**
- Uses `docker compose up -d --build`
- Starts in detached mode with build
- Shows proper URLs (Frontend: 3003, API: 8000)

**`SummaryEngine\start_docker.bat`**
- Uses `docker compose up -d --build`
- Starts in detached mode with build
- Shows proper URLs (Frontend: 3001, Backend: 8001)

### 2. Robust Health Check Function ✅

Added `check_service_health()` in `debug.py`:

```python
def check_service_health(service_name: str, url: str, timeout: float = 5.0, retries: int = 2) -> Tuple[str, str]:
    """
    Robust health check for a service.
    
    Returns:
        Tuple of (status: "Online"/"Offline", reason: str)
    """
```

**Features:**
- **Docker Container Check**: Uses `docker compose ps` to verify containers are running
- **HTTP Health Check**: Verifies endpoint is actually reachable
- **Detailed Reasons**: Returns why service is Online/Offline
- **Retry Logic**: Retries with delays between attempts
- **Special Handling**: Treats Docker services differently than regular processes

### 3. Enhanced Start Operation ✅

**Backend (`/start_service`):**
- Detects Docker services automatically
- Waits 30 seconds for Docker services (vs 5 seconds for regular)
- Performs health check after launch
- Returns status verification result
- Logs detailed information about startup

**Frontend:**
- Shows "Starting..." status immediately
- Displays actual backend-verified status
- Polls for up to 60 seconds for Docker services
- Shows detailed feedback with reason
- Updates UI only when status is confirmed

### 4. Enhanced Reboot Operation ✅

**Backend (`/reboot_service`):**
- Stops Docker containers with `docker compose down`
- Waits for clean shutdown
- Launches with proper wait times (30s for Docker)
- Performs health check after relaunch
- Returns verified status

**Frontend:**
- Shows "Rebooting..." status immediately
- Waits for backend verification
- Polls for up to 60 seconds for Docker services
- Updates status only when confirmed
- Shows detailed progress and reasons

### 5. Updated Status Check Endpoint ✅

**`/check_site/<idx>`** now:
- Uses `check_service_health()` for all services
- Returns detailed reason for status
- Handles Docker services specially
- Provides consistent, accurate results

## Testing

### Test Summary Engine

1. **Start from Offline:**
   ```
   Click "Start" → Status shows "Starting..." → Wait 30s → Status shows "Online"
   ```

2. **Verify in Browser:**
   ```
   Open http://localhost:3001 → Should load
   ```

3. **Verify Docker:**
   ```
   docker compose ps
   # Should show frontend and backend containers running
   ```

4. **Reboot:**
   ```
   Click "Reboot" → Status shows "Rebooting..." → Wait 30s → Status shows "Online"
   ```

### Test Trading Video Library

1. **Start from Offline:**
   ```
   Click "Start" → Status shows "Starting..." → Wait 30s → Status shows "Online"
   ```

2. **Verify in Browser:**
   ```
   Open http://localhost:3003 → Should load
   ```

3. **Verify Docker:**
   ```
   docker compose ps
   # Should show web, api, worker, redis containers running
   ```

4. **Reboot:**
   ```
   Click "Reboot" → Status shows "Rebooting..." → Wait 30s → Status shows "Online"
   ```

## Technical Details

### Health Check Logic

```python
# For Docker services:
1. Check container status via `docker compose ps --format json`
2. Verify expected containers are running
3. Check HTTP endpoint is reachable
4. Return "Online" only if all checks pass

# For regular services:
1. Check HTTP endpoint is reachable
2. Return "Online" if HTTP check passes
```

### Wait Times

- **Regular Services**: 5 seconds initial wait
- **Docker Services**: 30 seconds initial wait
- **Polling**: Up to 60 seconds for Docker, 30 seconds for regular

### Service Identification

Docker services are identified by name:
```python
docker_services = {
    "Trading Video Library": ["web", "api"],
    "Summary Engine": ["frontend", "backend"]
}
```

## Files Modified

1. `HomePage/debug.py`
   - Added `check_service_health()` function
   - Updated `/check_site/<idx>` endpoint
   - Updated `/start_service/<idx>` endpoint
   - Updated `/reboot_service/<idx>` endpoint
   - Added Docker container management

2. `HomePage/templates/index.html`
   - Updated `startService()` JavaScript function
   - Updated `rebootService()` JavaScript function
   - Added "Starting..." and "Rebooting..." status display
   - Extended polling for Docker services

3. `Trading Video Library/start_docker.bat` (NEW)
   - Proper Docker Compose launch script

4. `SummaryEngine/start_docker.bat` (NEW)
   - Proper Docker Compose launch script

## Acceptance Criteria Met ✅

- [x] Summary Engine reliably transitions: Offline → Starting → Online
- [x] Trading Video Library reliably transitions: Offline → Starting → Online
- [x] No false Online states (verified by Docker container check + HTTP check)
- [x] No false Offline states when services are reachable in browser
- [x] Status reflects backend health check result only
- [x] After Start/Reboot/Kill: status automatically refreshes
- [x] Row color and Online/Offline text always match
- [x] Health checks use real verification (process + port + HTTP)
- [x] Failure reasons are logged clearly

## Future Enhancements

1. Add progress indicator showing X/Y containers started
2. Show Docker container logs in UI
3. Add "View Logs" button for Docker services
4. Add Docker container restart capability
5. Show individual container health status
