# HomePage

A web application dashboard for Hughes & Company LLC, providing access to various trading and analysis tools.

## Features

- **Almanac Futures**: Historical futures data analysis
- **ES Historical Data**: E-mini S&P 500 historical data processing
- **Sector Ratio**: Sector ratio service for market data processing
- **Strategy Optimizer**: Trading strategy optimization tools
- **Tearsheet Generator**: Performance report generation
- **TWIFO Sharing**: Data sharing and collaboration tools

## Installation

1. Clone the repository:
```bash
git clone https://github.com/klefebvre6/homepage.git
cd homepage
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python main.py
```

## Service Dashboard (debug.py)

The Service Dashboard provides monitoring and control for all services.

### Running the Service Dashboard

**Important:** For the "Relaunch Page" button to work, run the dashboard using the launcher script:

**Windows (Batch):**
```bash
launch_service_dashboard.bat
```

**Windows (PowerShell):**
```powershell
.\launch_service_dashboard.ps1
```

The launcher automatically restarts the dashboard if it exits, enabling the relaunch functionality.

**Direct execution (relaunch button won't work):**
```bash
python debug.py
```

## Project Structure

```
HomePage/
├── main.py              # Main application entry point
├── debug.py             # Debug utilities
├── requirements.txt     # Python dependencies
├── templates/           # HTML templates
│   └── index.html      # Main dashboard page
├── assets/             # Static assets (images)
│   ├── almanac.png     # Almanac Futures icon
│   ├── compare.png     # Comparison tool icon
│   ├── dbf.png         # Database icon
│   ├── gsr.png         # GSR tool icon
│   ├── internal.png    # Internal tools icon
│   ├── optimizer.png   # Strategy optimizer icon
│   ├── options.png     # Options analysis icon
│   ├── tgm.png         # TGM tool icon
│   └── tkp.png         # TKP strategy icon
└── reboot_*.bat        # Windows batch files for service management
```

## Usage

The application provides a centralized dashboard for accessing various trading and analysis tools. Each icon represents a different tool or service that can be launched from the main interface.

## Development

- **main.py**: Contains the main Flask application and routing logic
- **debug.py**: Provides debugging and development utilities
- **templates/index.html**: The main dashboard HTML template
- **assets/**: Contains all static image assets used in the interface

## License

This project is proprietary to Hughes & Company LLC.

## Contact

For questions or support, contact Hughes & Company LLC.
