# PID-Based Service Lifecycle Management
**Date:** 2026-01-19
**Author:** Kevin Lefebvre

## Overview

The Service Dashboard now uses PID-based tracking for reliable service management. This solves issues where killing by port fails or finds the wrong process.

---

## How It Works

### 1. PID Tracking on START

When you start a service from the dashboard:
1. The `.bat` file is launched using `CREATE_NEW_CONSOLE`
2. The process PID is captured
3. PID is saved to `pids/<service_key>.pid`
4. Service key is derived from service name (e.g., "Agent Control Center" → `agent_control_center.pid`)

**Example:**
```
Service: Agent Control Center
PID: 12345
File: HomePage/pids/agent_control_center.pid
Contents: 12345
```

### 2. Reliable KILL Logic

When you kill a service:

**Step 1: PID-based kill (preferred)**
- Check if PID file exists for the service
- If yes: Read PID from file
- Verify process is still running (`tasklist`)
- Kill process tree (`taskkill /F /T /PID <pid>`)
- Delete PID file

**Step 2: Port-based kill (fallback)**
- If no PID file exists
- Or if PID process is not running
- Fall back to `netstat -ano | findstr :<port>`
- Find all PIDs using the port
- Kill each process tree

**Step 3: Already offline handling**
- If no PID found AND no port found
- Return success with `already_offline: true`
- UI updates to offline without showing error
- No "process not found" popup

### 3. REBOOT Function

New "Reboot" button that:
1. Kills the service (PID-first approach)
2. Waits 1 second for cleanup
3. Starts the service
4. Saves new PID
5. Polls status for 16 seconds
6. Updates UI when online

---

## Benefits

### Before (Port-Only)
- Port changed? Can't kill the service
- Service offline? "Process not found" error
- Multiple processes on same port? Kills wrong one
- No way to know which exact process to kill

### After (PID-First)
- Port changed? Still kills correct process
- Service offline? Silent success, UI updates
- Multiple processes? Kills exactly the right one
- Reliable process tree termination

---

## File Structure

```
HomePage/
├── debug.py                        # Service dashboard backend
├── pids/                           # PID tracking directory
│   ├── .gitignore                 # Ignore .pid files in git
│   ├── agent_control_center.pid   # Example PID file
│   ├── price_dashboard.pid        # Example PID file
│   └── ...                        # One file per service
└── templates/
    └── index.html                 # Dashboard UI
```

---

## Service Key Mapping

Service names are converted to keys using:
- Lowercase conversion
- Spaces replaced with underscores
- Hyphens replaced with underscores

**Examples:**
| Service Name | Service Key | PID File |
|--------------|-------------|----------|
| Agent Control Center | agent_control_center | agent_control_center.pid |
| Price Dashboard | price_dashboard | price_dashboard.pid |
| Summary Engine | summary_engine | summary_engine.pid |
| Trading Video Library | trading_video_library | trading_video_library.pid |

---

## API Endpoints

### `/kill_service/<idx>` (POST)
Kills a service using PID-first approach.

**Response (success, killed):**
```json
{
  "success": true,
  "message": "Killed Agent Control Center",
  "killed_pids": [12345],
  "method": "PID-based"
}
```

**Response (success, already offline):**
```json
{
  "success": true,
  "already_offline": true,
  "message": "Agent Control Center is already offline",
  "killed_pids": []
}
```

### `/start_service/<idx>` (POST)
Starts a service and saves its PID.

**Response:**
```json
{
  "success": true,
  "message": "Started Agent Control Center. Check console window.",
  "pid": 54321
}
```

### `/reboot_service/<idx>` (POST)
Kills then starts a service.

**Response:**
```json
{
  "success": true,
  "message": "Rebooted Agent Control Center",
  "killed_pids": [12345],
  "new_pid": 54321
}
```

---

## UI Behavior

### Kill Button
- **Process running:** Shows killed PIDs in alert
- **Already offline:** No alert, silently updates to red
- **Never shows:** "Process not found" error

### Start Button
- Launches service
- Saves PID
- Resets Kill button state

### Reboot Button (NEW)
- Orange button
- Kills + starts in one operation
- Polls for 16 seconds to confirm service is back online
- Updates UI automatically

---

## Troubleshooting

### "Failed to kill" error
**Cause:** Exception during kill operation (not "process not found")
**Solution:** Check logs in `HomePage/logs/web_app.log`

### PID file exists but process not running
**Normal:** Service crashed or was killed externally
**Behavior:** PID file is cleaned up, falls back to port kill

### Service won't start after reboot
**Cause:** Port still in use
**Solution:** Wait a few seconds, port may be in TIME_WAIT state
**Fix:** Reboot includes 1-second delay between kill and start

### Wrong process killed
**With PID tracking:** Cannot happen - exact PID is killed
**Without PID tracking:** Could happen if port is reused

---

## Logging

All operations are logged:

```
INFO - Kill request for Agent Control Center on port 8007
INFO -   Found saved PID: 12345
INFO - Killed process tree for PID 12345
INFO - Deleted PID file for Agent Control Center
```

```
INFO - Start request for Agent Control Center using C:\...\start_server.bat
INFO - Successfully started Agent Control Center (PID: 54321)
INFO - Saved PID 54321 for Agent Control Center to C:\...\pids\agent_control_center.pid
```

```
INFO - Reboot request for Agent Control Center
INFO -   Found saved PID: 12345
INFO - Killed process tree for PID 12345
INFO - Successfully started Agent Control Center (PID: 54321)
INFO - Rebooted Agent Control Center - Killed PIDs: [12345], New PID: 54321
```

---

## Best Practices

1. **Always use the dashboard to start services** - ensures PID tracking
2. **Use Reboot instead of Kill+Start** - more reliable, one operation
3. **Check PID column** - shows if service is tracked
4. **Review logs** - all operations are logged

---

## Technical Details

### Process Tree Termination
```powershell
taskkill /F /T /PID <pid>
```
- `/F` = Force termination
- `/T` = Terminate process tree (parent + all children)
- `/PID` = Specific process ID

### PID File Format
```
12345
```
- Plain text file
- Single line containing PID
- No metadata, just the number

### Cleanup
- PID files are deleted after successful kill
- PID files persist if process crashes (cleaned up on next kill)
- .gitignore excludes PID files from version control

---

**End of documentation**
