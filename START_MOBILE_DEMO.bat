@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "LAN_IP="
for /f "tokens=2 delims=:" %%A in ('ipconfig ^| findstr /R /C:"IPv4 Address"') do (
    set "CAND=%%A"
    set "CAND=!CAND: =!"
    echo !CAND! | findstr /B "127." >nul || echo !CAND! | findstr /B "169.254." >nul || (
        if not defined LAN_IP set "LAN_IP=!CAND!"
    )
)
if not defined LAN_IP set "LAN_IP=127.0.0.1"

echo ============================================================================
echo  AnastoSense Mobile Demonstration Server (Team EUREKA)
echo  Research prototype - Not for clinical use - Fictional/synthetic data only
echo ============================================================================
echo.
echo  Laptop Wi-Fi / LAN URL for AnastoSense Android APK:
echo      http://%LAN_IP%:8000
echo.
echo  Emulator URL (if using Android Studio AVD on this laptop):
echo      http://10.0.2.2:8000
echo.
echo  Note: Keep this window open during the demonstration.
echo        If your phone cannot connect over Wi-Fi, allow TCP port 8000 on
echo        Private networks in Windows Defender Firewall.
echo ============================================================================
echo.

".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
pause
